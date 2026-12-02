"""batchbench — LOCALMIND block 2.4: what does batching buy?

Starts llama-server with N slots (--parallel N) and sends N requests at the SAME moment, so
llama.cpp decodes them together in one batch (continuous batching). Repeats for several N.

Measures, per N:
  throughput  = all generated tokens / wall time of the round   (what the company cares about)
  per-user    = each request's own decode tok/s                  (what one user feels)

Reuses localbench (inference-lab/benchmarks) for config, server start/stop and stream parsing.

Run from the repo root:
  python gpu-and-quantization-lab/batch-inference/batchbench.py --slots 1,2,4,8,16 --gpu-layers 99
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import secrets
import statistics
import sys
import threading
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "inference-lab" / "benchmarks"))

from localbench.config import ConfigError, load_config  # noqa: E402
from localbench.engines import (  # noqa: E402
    EngineError, LlamaCppServer, Ollama, build_messages, find_llama_server)
from localbench.metrics import Measurement, StreamError  # noqa: E402
from localbench.sysinfo import gpu_memory_used_mib, gpu_snapshot, hardware_snapshot  # noqa: E402

log = logging.getLogger("batchbench")


@dataclass(frozen=True)
class RoundResult:
    slots: int
    round_index: int
    warmup: bool
    wall_s: float
    total_gen_tokens: int
    throughput_tps: float  # all users together
    per_user_decode_tps_median: float | None
    per_user_decode_tps_min: float | None
    ttft_ms_median: float | None
    ttft_ms_max: float | None  # the unluckiest user's wait
    vram_used_mib: float | None


def _r(x: float | None, nd: int = 2) -> float | None:
    return None if x is None else round(x, nd)


def summarise_round(slots: int, round_index: int, warmup: bool, wall_s: float,
                    ms: Sequence[Measurement], vram_mib: float | None) -> RoundResult:
    gen = sum(m.gen_tokens or 0 for m in ms)
    # engine-side decode speed when the engine reports it (llama.cpp), else our own clock (vLLM)
    dec = [d for d in (m.decode_tps if m.decode_tps is not None else m.client_decode_tps for m in ms) if d is not None]
    ttft = [m.ttft_ms for m in ms if m.ttft_ms is not None]
    return RoundResult(
        slots=slots, round_index=round_index, warmup=warmup, wall_s=round(wall_s, 3),
        total_gen_tokens=gen,
        throughput_tps=round(gen / wall_s, 2) if wall_s > 0 else 0.0,
        per_user_decode_tps_median=_r(statistics.median(dec)) if dec else None,
        per_user_decode_tps_min=_r(min(dec)) if dec else None,
        ttft_ms_median=_r(statistics.median(ttft)) if ttft else None,
        ttft_ms_max=_r(max(ttft)) if ttft else None,
        vram_used_mib=_r(vram_mib),
    )


def summarise(rounds: Sequence[RoundResult]) -> list[dict[str, object]]:
    """One row per slot count: medians over the measured (non-warm-up) rounds."""
    by_slots: dict[int, list[RoundResult]] = {}
    for r in rounds:
        if not r.warmup:
            by_slots.setdefault(r.slots, []).append(r)
    rows = []
    base: float | None = None
    for slots in sorted(by_slots):
        rs = by_slots[slots]

        def med(attr: str) -> float | None:
            vals = [getattr(r, attr) for r in rs if getattr(r, attr) is not None]
            return _r(statistics.median(vals)) if vals else None

        thr = med("throughput_tps")
        if base is None:
            base = thr
        rows.append({
            "slots": slots, "n_rounds": len(rs),
            "throughput_tps": thr,
            "throughput_vs_first": _r(thr / base) if thr and base else None,
            "per_user_decode_tps": med("per_user_decode_tps_median"),
            "per_user_decode_tps_min": med("per_user_decode_tps_min"),
            "ttft_ms_median": med("ttft_ms_median"),
            "ttft_ms_max": med("ttft_ms_max"),
            "vram_used_mib": max((r.vram_used_mib for r in rs if r.vram_used_mib is not None), default=None),
        })
    return rows


def run_round(srv: LlamaCppServer, n: int, system_prompt: str, user_prompt: str) -> tuple[float, list[Measurement]]:
    """Send n requests that start together (a barrier releases all threads at once)."""
    barrier = threading.Barrier(n)

    def one(_: int) -> Measurement:
        msgs = build_messages(system_prompt, user_prompt, secrets.token_hex(4))  # unique -> no prefix-cache reuse
        barrier.wait()
        return srv.chat(msgs)

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n) as pool:
        ms = list(pool.map(one, range(n)))
    return time.perf_counter() - start, ms


def parse_slots(value: str) -> list[int]:
    out = [int(v) for v in value.split(",") if v.strip()]
    if not out or any(n < 1 for n in out):
        raise ValueError("--slots needs positive integers, e.g. 1,2,4,8")
    return out


def format_table(rows: Sequence[dict[str, object]]) -> str:
    cols = [("slots", 5), ("throughput_tps", 10), ("throughput_vs_first", 8), ("per_user_decode_tps", 10),
            ("per_user_decode_tps_min", 9), ("ttft_ms_median", 9), ("ttft_ms_max", 9), ("vram_used_mib", 9)]
    heads = ["slots", "total t/s", "x vs 1st", "user t/s", "worst", "TTFT ms", "TTFT max", "VRAM MiB"]
    line = "  ".join(h.ljust(w) for h, (_, w) in zip(heads, cols))
    out = [line, "-" * len(line)]
    for row in rows:
        out.append("  ".join(("-" if row.get(k) is None else str(row[k])).ljust(w) for k, w in cols))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    p = argparse.ArgumentParser(prog="batchbench", description="llama.cpp batching benchmark (LOCALMIND 2.4)")
    p.add_argument("--config", type=Path, default=REPO / "inference-lab" / "benchmarks" / "config.toml")
    p.add_argument("--tag", default="qwen2.5:3b", help="Ollama tag whose GGUF blob to load")
    p.add_argument("--prompt", default="short", help="prompt name from config.toml")
    p.add_argument("--slots", default="1,2,4,8,16")
    p.add_argument("--rounds", type=int, default=3, help="measured rounds per slot count")
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--gpu-layers", type=int, default=None, help="-ngl (omit on CPU-only machines)")
    p.add_argument("--out-dir", type=Path, default=HERE / "results")
    args = p.parse_args(argv)

    try:
        cfg = load_config(args.config)
        slots_list = parse_slots(args.slots)
    except (ConfigError, ValueError) as exc:
        log.error("%s", exc)
        return 2
    if args.prompt not in cfg.prompts:
        log.error("unknown prompt '%s' (have: %s)", args.prompt, ", ".join(cfg.prompts))
        return 2
    user_prompt = cfg.prompts[args.prompt]

    started = datetime.now(timezone.utc)
    out_dir = args.out_dir / f"{started:%Y%m%d-%H%M%S}-{cfg.machine_label}-batch"
    meta: dict = {
        "started_at_utc": started.isoformat(timespec="seconds"), "machine_label": cfg.machine_label,
        "hardware": hardware_snapshot(), "gpu": gpu_snapshot(), "model_tag": args.tag, "prompt": args.prompt,
        "slots_tested": slots_list, "rounds": args.rounds, "warmup": args.warmup, "gpu_layers": args.gpu_layers,
        "ctx_per_slot": cfg.run.ctx_size, "max_tokens": cfg.run.max_tokens, "completed": False, "llamacpp_args": {},
    }
    rounds: list[RoundResult] = []
    code = 0
    try:
        ollama = Ollama(cfg.ollama_base_url, cfg.run)
        blob = ollama.blob_path(args.tag)
        ollama.unload_all()  # nothing else on the GPU
        bin_dir = cfg.llamacpp_bin_dir if cfg.llamacpp_bin_dir.exists() else REPO / "inference-lab" / "llama-cpp" / "bin"
        binary = find_llama_server(bin_dir)
        for n in slots_list:
            # each slot keeps the same context size as in the single-request benchmarks
            settings = replace(cfg.run, parallel=n, ctx_size=cfg.run.ctx_size * n, n_gpu_layers=args.gpu_layers)
            log_path = out_dir / "logs" / f"llama-server-slots{n}.log"
            with LlamaCppServer(binary, blob, settings, log_path) as srv:
                meta["llamacpp_version"] = srv.version()
                meta["llamacpp_args"][str(n)] = ["llama-server"] + [
                    blob.name if a == str(blob) else a for a in srv.command()[1:]]
                for i in range(args.warmup + args.rounds):
                    warm = i < args.warmup
                    wall, ms = run_round(srv, n, cfg.system_prompt, user_prompt)
                    r = summarise_round(n, i, warm, wall, ms, gpu_memory_used_mib())
                    rounds.append(r)
                    log.info("slots=%-2d round %d%s  wall=%.2fs  total=%.1f tok/s  user median=%s tok/s  ttft max=%s ms",
                             n, i + 1, " (warm-up)" if warm else "", r.wall_s, r.throughput_tps,
                             r.per_user_decode_tps_median, r.ttft_ms_max)
        meta["completed"] = True
    except (EngineError, StreamError) as exc:
        log.error("stopped: %s", exc)
        code = 1
    except KeyboardInterrupt:
        code = 130
    finally:
        meta["finished_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if rounds:
            summary = summarise(rounds)
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "results.json").write_text(json.dumps(
                {"meta": meta, "summary": summary, "rounds": [asdict(r) for r in rounds]}, indent=2), encoding="utf-8")
            with (out_dir / "rounds.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(RoundResult.__dataclass_fields__))
                w.writeheader()
                w.writerows(asdict(r) for r in rounds)
            with (out_dir / "summary.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(summary[0]))
                w.writeheader()
                w.writerows(summary)
            print("\n" + format_table(summary))
            print(f"\nresults: {out_dir}")
    return code


if __name__ == "__main__":
    sys.exit(main())
