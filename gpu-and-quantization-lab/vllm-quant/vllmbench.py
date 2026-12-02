"""vllmbench — LOCALMIND block 2.5: GPTQ vs AWQ (vs FP16) on ONE engine (vLLM).

Same engine for every model, so only the quantization method changes (one variable at a time).
Same prompts, system prompt, max_tokens, temperature and nonce trick as localbench.

Per model it starts `vllm serve`, waits for /health, runs warm-up + measured requests for each
prompt, optionally a batching test (--slots), then stops the server and keeps the key lines of
vLLM's own log (weights memory, KV cache size, max concurrency, chosen kernel).

vLLM reports token COUNTS but not timings, so speed is measured on our clock:
  TTFT (ms)           request sent -> first visible text
  decode tok/s        tokens after the first / time after the first   (client_decode_tps)
  prefill tok/s ~     prompt tokens / TTFT   (approximate: TTFT also includes HTTP + scheduling)

Block 2.6 adds --tp: tensor parallelism (each layer split across N GPUs, all-reduce after
attention and after the FFN). --tp 1,2 runs every model on 1 GPU and then on 2 GPUs.

Linux + NVIDIA only (vLLM). Run from the repo root:
  python gpu-and-quantization-lab/vllm-quant/vllmbench.py --models gptq,awq,fp16
  CUDA_VISIBLE_DEVICES=0,1 python gpu-and-quantization-lab/vllm-quant/vllmbench.py --models gptq --tp 1,2
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "inference-lab" / "benchmarks"))
sys.path.insert(0, str(HERE.parent / "batch-inference"))

from localbench.config import ConfigError, load_config  # noqa: E402
from localbench.engines import EngineError, _stream_lines, build_messages  # noqa: E402
from localbench.metrics import Measurement, StreamError, parse_openai_stream  # noqa: E402
from localbench.sysinfo import gpu_memory_used_mib, gpu_snapshot, hardware_snapshot  # noqa: E402

log = logging.getLogger("vllmbench")

# Official Qwen repos on Hugging Face (open weights). Same base model, three weight formats.
MODELS: dict[str, str] = {
    "fp16": "Qwen/Qwen2.5-3B-Instruct",             # baseline: 16-bit weights (stored BF16 -> run as FP16)
    "gptq": "Qwen/Qwen2.5-3B-Instruct-GPTQ-Int4",   # 4-bit, GPTQ (error-compensating rounding)
    "awq": "Qwen/Qwen2.5-3B-Instruct-AWQ",          # 4-bit, AWQ (activation-aware scaling)
}

# vLLM log lines worth keeping as evidence (memory, KV cache, kernel/backend choice)
LOG_KEYWORDS = ("model loading took", "kv cache", "maximum concurrency", "quantiz", "kernel",
                "backend", "dtype", "cuda graph", "memory", "marlin", "version")


class VllmServer:
    """Context manager: start `vllm serve`, wait until healthy, stop it (whole process group)."""

    def __init__(self, repo: str, port: int, max_model_len: int, gpu_mem_util: float, seed: int,
                 max_tokens: int, temperature: float, timeout_s: float, log_path: Path, tp: int = 1) -> None:
        self.repo, self.port, self.tp = repo, port, tp
        self.max_model_len, self.gpu_mem_util, self.seed = max_model_len, gpu_mem_util, seed
        self.max_tokens, self.temperature, self.timeout_s = max_tokens, temperature, timeout_s
        self.log_path = log_path
        self.base_url = f"http://127.0.0.1:{port}"
        self._proc: subprocess.Popen | None = None
        self._log = None

    def command(self) -> list[str]:
        exe = shutil.which("vllm")
        head = [exe, "serve"] if exe else [sys.executable, "-m", "vllm.entrypoints.cli.main", "serve"]
        return [*head, self.repo,
                "--host", "127.0.0.1", "--port", str(self.port),
                "--dtype", "float16",                    # T4 (compute 7.5) has no BF16
                "--max-model-len", str(self.max_model_len),
                "--gpu-memory-utilization", str(self.gpu_mem_util),
                "--seed", str(self.seed),
                "--no-enable-prefix-caching",            # same as our nonce trick: no reuse between requests
                "--tensor-parallel-size", str(self.tp)]  # 1 = one GPU; 2 = every layer split over 2 GPUs

    def __enter__(self) -> VllmServer:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = self.log_path.open("w", encoding="utf-8")
        log.info("starting: %s", " ".join(self.command()))
        self._proc = subprocess.Popen(self.command(), stdout=self._log, stderr=subprocess.STDOUT,
                                      start_new_session=True)  # own process group -> clean stop
        start = time.perf_counter()
        while True:
            if self._proc.poll() is not None:
                self._close()
                raise EngineError(f"vllm exited with code {self._proc.returncode}; last log lines:\n{self.log_tail()}")
            try:
                with urllib.request.urlopen(f"{self.base_url}/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            if time.perf_counter() - start > 1200:
                self.__exit__()
                raise EngineError("vllm not healthy after 20 min")
            time.sleep(2)
        log.info("vllm ready in %.0f s", time.perf_counter() - start)
        return self

    def __exit__(self, *exc: object) -> None:
        if self._proc and self._proc.poll() is None:
            try:
                os.killpg(self._proc.pid, signal.SIGTERM)
                self._proc.wait(timeout=60)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                try:
                    os.killpg(self._proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self._close()

    def _close(self) -> None:
        if self._log:
            self._log.close()
            self._log = None

    def log_tail(self, n: int = 30) -> str:
        try:
            return "\n".join(self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
        except OSError:
            return "(no log)"

    def chat(self, messages: list[dict[str, str]]) -> Measurement:
        body = {
            "model": self.repo, "messages": messages, "stream": True,
            "max_tokens": self.max_tokens, "temperature": self.temperature, "seed": self.seed,
            "stream_options": {"include_usage": True},   # final chunk carries token counts
        }
        return parse_openai_stream(_stream_lines(f"{self.base_url}/v1/chat/completions", body, self.timeout_s))


def log_highlights(text: str, limit: int = 60) -> list[str]:
    """Keep only the log lines that explain memory and kernel choices."""
    out = [ln.strip() for ln in text.splitlines() if any(k in ln.lower() for k in LOG_KEYWORDS)]
    return out[:limit]


def hf_revision(repo: str) -> str | None:
    """Exact model commit on Hugging Face (so the run is reproducible)."""
    try:
        from huggingface_hub import HfApi
        return HfApi().model_info(repo).sha
    except Exception as exc:  # noqa: BLE001 - evidence only, never fatal
        log.warning("could not read revision of %s: %s", repo, exc)
        return None


@dataclass(frozen=True)
class Run:
    model: str
    repo: str
    tp: int
    prompt_name: str
    run_index: int
    warmup: bool
    ttft_ms: float | None
    total_ms: float
    prompt_tokens: int | None
    cached_tokens: int | None
    gen_tokens: int | None
    prefill_tps_approx: float | None
    decode_tps: float | None
    finish_reason: str | None
    vram_used_mib: float | None
    output_text: str


def make_run(model: str, repo: str, prompt: str, i: int, warm: bool, m: Measurement,
             vram: float | None, tp: int = 1) -> Run:
    pre = None
    if m.prompt_tokens and m.ttft_ms:
        pre = round(m.prompt_tokens / (m.ttft_ms / 1000), 1)
    dec = m.client_decode_tps
    return Run(model, repo, tp, prompt, i, warm, None if m.ttft_ms is None else round(m.ttft_ms, 1),
               round(m.total_ms, 1), m.prompt_tokens, m.cached_tokens, m.gen_tokens, pre,
               None if dec is None else round(dec, 2), m.finish_reason, vram, m.text)


def summarise(runs: Sequence[Run]) -> list[dict[str, object]]:
    """Median per (model, tp, prompt) over measured (non-warm-up) runs."""
    groups: dict[tuple[str, int, str], list[Run]] = {}
    for r in runs:
        if not r.warmup:
            groups.setdefault((r.model, r.tp, r.prompt_name), []).append(r)
    rows = []
    for (model, tp, prompt), rs in groups.items():
        def med(attr: str) -> float | None:
            vals = [getattr(r, attr) for r in rs if getattr(r, attr) is not None]
            return round(statistics.median(vals), 2) if vals else None
        rows.append({"model": model, "tp": tp, "prompt": prompt, "n_runs": len(rs),
                     "prompt_tokens": med("prompt_tokens"), "ttft_ms": med("ttft_ms"),
                     "prefill_tps_approx": med("prefill_tps_approx"), "decode_tps": med("decode_tps"),
                     "gen_tokens": med("gen_tokens"),
                     "vram_used_mib": max((r.vram_used_mib for r in rs if r.vram_used_mib is not None), default=None)})
    return rows


def format_table(rows: Sequence[dict[str, object]]) -> str:
    cols = [("model", 6), ("tp", 3), ("prompt", 6), ("prompt_tokens", 7), ("ttft_ms", 8), ("prefill_tps_approx", 10),
            ("decode_tps", 8), ("gen_tokens", 6), ("vram_used_mib", 9)]
    heads = ["model", "tp", "prompt", "p.tok", "TTFT ms", "prefill~", "decode", "gen", "VRAM MiB"]
    line = "  ".join(h.ljust(w) for h, (_, w) in zip(heads, cols))
    out = [line, "-" * len(line)]
    for row in rows:
        out.append("  ".join(("-" if row.get(k) is None else str(row[k])).ljust(w) for k, w in cols))
    return "\n".join(out)


def parse_list(value: str, allowed: Sequence[str] | None = None) -> list[str]:
    out = [v.strip() for v in value.split(",") if v.strip()]
    if not out:
        raise ValueError("empty list")
    if allowed is not None:
        bad = [v for v in out if v not in allowed]
        if bad:
            raise ValueError(f"unknown: {', '.join(bad)} (allowed: {', '.join(allowed)})")
    return out


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(prog="vllmbench", description="GPTQ vs AWQ vs FP16 on vLLM (LOCALMIND 2.5)")
    p.add_argument("--config", type=Path, default=REPO / "inference-lab" / "benchmarks" / "config.toml")
    p.add_argument("--models", default="gptq,awq,fp16", help=f"comma list of {', '.join(MODELS)}")
    p.add_argument("--prompts", default="short,long")
    p.add_argument("--slots", default="", help="optional batching test, e.g. 1,8,32 (short prompt)")
    p.add_argument("--tp", default="1", help="tensor-parallel sizes to test, e.g. 1,2 (needs that many GPUs)")
    p.add_argument("--gpu-mem-util", type=float, default=0.9, help="vLLM reserves this share of VRAM")
    p.add_argument("--max-model-len", type=int, default=4096)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--out-dir", type=Path, default=HERE / "results")
    args = p.parse_args(argv)

    try:
        cfg = load_config(args.config)
        models = parse_list(args.models, list(MODELS))
        prompts = parse_list(args.prompts, list(cfg.prompts))
        slots = [int(s) for s in parse_list(args.slots)] if args.slots.strip() else []
        tps = [int(t) for t in parse_list(args.tp)]
        if any(t < 1 for t in tps):
            raise ValueError("--tp needs positive integers")
    except (ConfigError, ValueError) as exc:
        log.error("%s", exc)
        return 2

    import batchbench  # reuse the concurrent-round code from block 2.4
    try:
        import vllm
        vllm_version = vllm.__version__
    except ImportError:
        log.error("vllm is not installed (pip install vllm) - Linux + NVIDIA only")
        return 2

    started = datetime.now(timezone.utc)
    out_dir = args.out_dir / f"{started:%Y%m%d-%H%M%S}-{cfg.machine_label}-vllm"
    s = cfg.run
    meta: dict = {
        "started_at_utc": started.isoformat(timespec="seconds"), "machine_label": cfg.machine_label,
        "hardware": hardware_snapshot(), "gpu": gpu_snapshot(), "vllm_version": vllm_version,
        "settings": {"max_tokens": s.max_tokens, "temperature": s.temperature, "seed": s.seed,
                     "runs": s.runs, "warmup_runs": s.warmup_runs, "max_model_len": args.max_model_len,
                     "gpu_mem_util": args.gpu_mem_util, "dtype": "float16", "prefix_caching": False},
        "models": {}, "completed": False,
    }
    runs: list[Run] = []
    batch_rows: list[dict] = []
    code = 0
    try:
        for name, tp in [(m, t) for m in models for t in tps]:
            repo = MODELS[name]
            key = name if tps == [1] else f"{name}-tp{tp}"
            info: dict = {"repo": repo, "tp": tp, "revision": hf_revision(repo)}
            meta["models"][key] = info
            log_path = out_dir / "logs" / f"vllm-{key}.log"
            srv = VllmServer(repo, args.port, args.max_model_len, args.gpu_mem_util, s.seed,
                             s.max_tokens, s.temperature, s.timeout_s, log_path, tp=tp)
            cmd = srv.command()
            info["command"] = ["vllm", "serve"] + cmd[cmd.index(repo):]
            t0 = time.perf_counter()
            try:
                with srv:
                    info["startup_s"] = round(time.perf_counter() - t0, 1)
                    for prompt in prompts:
                        for i in range(s.warmup_runs + s.runs):
                            warm = i < s.warmup_runs
                            msgs = build_messages(cfg.system_prompt, cfg.prompts[prompt], secrets.token_hex(4))
                            r = make_run(name, repo, prompt, i, warm, srv.chat(msgs), gpu_memory_used_mib(), tp)
                            runs.append(r)
                            log.info("%-4s tp=%d %-5s run %d%s  ttft=%s ms  decode=%s tok/s  gen=%s",
                                     name, tp, prompt, i + 1, " (warm-up)" if warm else "", r.ttft_ms,
                                     r.decode_tps, r.gen_tokens)
                    rounds = []
                    for n in slots:
                        for i in range(1 + 3):  # 1 warm-up + 3 measured, like block 2.4
                            wall, ms = batchbench.run_round(srv, n, cfg.system_prompt, cfg.prompts["short"])
                            rr = batchbench.summarise_round(n, i, i == 0, wall, ms, gpu_memory_used_mib())
                            rounds.append(rr)
                            log.info("%-4s tp=%d slots=%-2d round %d%s  total=%.1f tok/s  user=%s tok/s  ttft max=%s ms",
                                     name, tp, n, i + 1, " (warm-up)" if i == 0 else "", rr.throughput_tps,
                                     rr.per_user_decode_tps_median, rr.ttft_ms_max)
                    for row in batchbench.summarise(rounds):
                        batch_rows.append({"model": name, "tp": tp, **row})
            finally:
                info["log_highlights"] = log_highlights(
                    log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else "")
        meta["completed"] = True
    except (EngineError, StreamError) as exc:
        log.error("stopped: %s", exc)
        code = 1
    except KeyboardInterrupt:
        code = 130
    finally:
        meta["finished_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        out_dir.mkdir(parents=True, exist_ok=True)
        summary = summarise(runs)
        (out_dir / "results.json").write_text(json.dumps(
            {"meta": meta, "summary": summary, "batch": batch_rows, "runs": [asdict(r) for r in runs]},
            indent=2), encoding="utf-8")
        if runs:
            with (out_dir / "runs.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(Run.__dataclass_fields__))
                w.writeheader()
                w.writerows(asdict(r) for r in runs)
            with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(summary[0]))
                w.writeheader()
                w.writerows(summary)
            print("\n" + format_table(summary))
        if batch_rows:
            with (out_dir / "batch.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(batch_rows[0]))
                w.writeheader()
                w.writerows(batch_rows)
            print("\nbatching:")
            for row in batch_rows:
                print(f"  {row['model']:<5} tp={row['tp']} slots={row['slots']:<3} total={row['throughput_tps']} tok/s  "
                      f"user={row['per_user_decode_tps']} tok/s  ttft max={row['ttft_ms_max']} ms  "
                      f"VRAM={row['vram_used_mib']}")
        print(f"\nresults: {out_dir}")
    return code


if __name__ == "__main__":
    sys.exit(main())
