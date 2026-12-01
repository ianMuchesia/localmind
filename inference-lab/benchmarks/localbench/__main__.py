"""Run the benchmark.  From inference-lab/benchmarks:  python3 -m localbench --help"""

from __future__ import annotations

import argparse
import logging
import secrets
import sys
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path

from .config import BenchConfig, ConfigError, load_config
from .engines import EngineError, LlamaCppServer, Ollama, build_messages, find_llama_server
from .metrics import Measurement, StreamError
from .report import RunRecord, format_summary_table, summarise, write_results
from .sysinfo import (gpu_memory_used_mib, gpu_snapshot, hardware_snapshot, mem_available_gib, power_state,
                      process_memory)

LAB_DIR = Path(__file__).resolve().parents[2]  # .../inference-lab
log = logging.getLogger("localbench")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="localbench", description="Ollama vs llama.cpp benchmark (LOCALMIND Phase 1)")
    p.add_argument("--config", type=Path, default=Path(__file__).resolve().parent.parent / "config.toml")
    p.add_argument("--engines", default="ollama,llamacpp", help="comma list: ollama,llamacpp")
    p.add_argument("--quants", default="", help="only these quants, e.g. Q4_K_M (default: all in config)")
    p.add_argument("--prompts", default="", help="only these prompt names, e.g. short (default: all)")
    p.add_argument("--runs", type=int, help="override measured runs per combination")
    p.add_argument("--warmup", type=int, help="override warm-up runs per combination")
    p.add_argument("--gpu-layers", default="",
                   help="llama.cpp only: comma list of -ngl values to test, e.g. 0,9,18,27,99 "
                        "(default: don't pass -ngl)")
    p.add_argument("--out-dir", type=Path, default=LAB_DIR / "results")
    return p.parse_args(argv)


def _csv_set(value: str) -> set[str]:
    return {v.strip() for v in value.split(",") if v.strip()}


def parse_gpu_layers(value: str) -> list[int | None]:
    """'0,9,99' -> [0, 9, 99] in the given order; '' -> [None] (one run, -ngl not passed)."""
    out: list[int | None] = []
    for v in value.split(","):
        v = v.strip()
        if not v:
            continue
        n = int(v)
        if n < 0:
            raise ValueError(f"--gpu-layers values must be >= 0, got {n}")
        out.append(n)
    return out or [None]


def run_prompts(
    *, engine: str, model_tag: str, quant: str, cfg: BenchConfig,
    chat: Callable[[list[dict[str, str]]], Measurement], pid: Callable[[], int | None],
    gpu_layers: int | None = None,
) -> list[RunRecord]:
    """Warm-up runs, then measured runs, for every prompt. A fresh random ID per request
    defeats the prefix cache (see build_messages)."""
    records: list[RunRecord] = []
    for prompt_name, user_prompt in cfg.prompts.items():
        total = cfg.run.warmup_runs + cfg.run.runs
        for i in range(total):
            warmup = i < cfg.run.warmup_runs
            messages = build_messages(cfg.system_prompt, user_prompt, secrets.token_hex(4))
            m = chat(messages)
            mem = process_memory(pid())
            rec = RunRecord.build(engine=engine, model_tag=model_tag, quant=quant, prompt_name=prompt_name,
                                  run_index=i, warmup=warmup, m=m, mem=mem,
                                  gpu_layers=gpu_layers, vram_mib=gpu_memory_used_mib())
            records.append(rec)
            ngl = "" if gpu_layers is None else f" ngl={gpu_layers}"
            log.info("%-8s %-7s%s %-5s run %d/%d%s  ttft=%sms prefill=%s tok/s decode=%s tok/s gen=%s cached=%s vram=%s",
                     engine, quant, ngl, prompt_name, i + 1, total, " (warm-up)" if warmup else "",
                     rec.ttft_ms, rec.prefill_tps, rec.decode_tps, rec.gen_tokens, rec.cached_tokens,
                     rec.vram_used_mib)
    return records


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    args = parse_args(argv)
    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        log.error("config: %s", exc)
        return 2
    if args.runs is not None or args.warmup is not None:
        cfg = replace(cfg, run=replace(cfg.run,
                                       runs=args.runs if args.runs is not None else cfg.run.runs,
                                       warmup_runs=args.warmup if args.warmup is not None else cfg.run.warmup_runs))
    engines = _csv_set(args.engines)
    if not engines <= {"ollama", "llamacpp"}:
        log.error("unknown engine in --engines: %s", args.engines)
        return 2
    try:
        gpu_layers_list = parse_gpu_layers(args.gpu_layers)
    except ValueError as exc:
        log.error("%s", exc)
        return 2
    quants, prompt_names = _csv_set(args.quants), _csv_set(args.prompts)
    models = [m for m in cfg.models if not quants or m.quant in quants]
    if prompt_names:
        cfg = replace(cfg, prompts={k: v for k, v in cfg.prompts.items() if k in prompt_names})
    if not models or not cfg.prompts:
        log.error("nothing to run: check --quants / --prompts against config.toml")
        return 2

    power = power_state()
    if power.get("on_ac_power") is False:
        log.warning("running on BATTERY — laptops throttle unplugged; results will not match plugged-in runs")

    started = datetime.now(timezone.utc)
    out_dir = args.out_dir / f"{started:%Y%m%d-%H%M%S}-{cfg.machine_label}"
    ollama = Ollama(cfg.ollama_base_url, cfg.run)
    meta: dict = {
        "started_at_utc": started.isoformat(timespec="seconds"),
        "machine_label": cfg.machine_label,
        "hardware": hardware_snapshot(),
        "gpu": gpu_snapshot(),
        "gpu_layers_tested": gpu_layers_list,
        "power_at_start": power,
        "settings": asdict(cfg.run),
        "system_prompt": cfg.system_prompt,
        "prompts": cfg.prompts,
        "engines": sorted(engines),
        "models": {},
        "versions": {},
        "llamacpp_startup_ms": {},
        "completed": False,
    }
    records: list[RunRecord] = []
    exit_code = 0
    try:
        meta["versions"]["ollama"] = ollama.version()  # also proves Ollama is reachable
        bin_dir = cfg.llamacpp_bin_dir if cfg.llamacpp_bin_dir.exists() else LAB_DIR / "llama-cpp" / "bin"
        binary = find_llama_server(bin_dir) if "llamacpp" in engines else None

        for model in models:
            blob = ollama.blob_path(model.ollama_tag)
            details = ollama.model_details(model.ollama_tag)
            meta["models"][model.quant] = {"ollama_tag": model.ollama_tag, "gguf_blob": blob.name,
                                           "reported_quant": details.get("quantization_level"),
                                           "parameter_size": details.get("parameter_size")}
            if details.get("quantization_level") not in (None, model.quant):
                log.warning("config says %s but Ollama reports %s for %s",
                            model.quant, details.get("quantization_level"), model.ollama_tag)

            if "ollama" in engines:
                ollama.unload_all()  # start from a clean state: load time lands in the warm-up run
                records += run_prompts(engine="ollama", model_tag=model.ollama_tag, quant=model.quant, cfg=cfg,
                                       chat=lambda msgs, tag=model.ollama_tag: ollama.chat(tag, msgs),
                                       pid=lambda b=blob: ollama.runner_pid(b))
                ollama.unload_all()  # free RAM before the other engine runs

            if binary is not None:
                ollama.unload_all()
                for ngl in gpu_layers_list:  # a fresh server per -ngl value: layers are placed at load time
                    settings = replace(cfg.run, n_gpu_layers=ngl)
                    suffix = "" if ngl is None else f"-ngl{ngl}"
                    log_path = out_dir / "logs" / f"llama-server-{model.quant}{suffix}.log"
                    with LlamaCppServer(binary, blob, settings, log_path) as srv:
                        meta["versions"]["llamacpp"] = srv.version()
                        meta["llamacpp_startup_ms"][f"{model.quant}{suffix}"] = round(srv.startup_ms or 0)
                        # record flags, not local paths (results are committed to a public repo)
                        meta["llamacpp_args"] = ["llama-server"] + [
                            blob.name if a == str(blob) else a for a in srv.command()[1:]]
                        records += run_prompts(engine="llamacpp", model_tag=model.ollama_tag, quant=model.quant,
                                               cfg=cfg, chat=srv.chat, pid=lambda s=srv: s.pid, gpu_layers=ngl)
        meta["completed"] = True
    except (EngineError, StreamError) as exc:
        log.error("benchmark stopped: %s", exc)
        exit_code = 1
    except KeyboardInterrupt:
        log.warning("interrupted — saving the runs completed so far")
        exit_code = 130
    finally:
        meta["finished_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        meta["power_at_end"] = power_state()
        meta["mem_available_gib_at_end"] = mem_available_gib()
        if records:
            paths = write_results(out_dir, meta, records)
            print("\n" + format_summary_table(summarise(records)))
            print(f"\nresults: {paths['json'].parent}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())