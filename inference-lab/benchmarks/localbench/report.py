"""Results: one row per request, a median summary per combination, written as JSON + CSV."""

from __future__ import annotations

import csv
import json
import statistics
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from .metrics import Measurement
from .sysinfo import ProcessMemory


@dataclass(frozen=True)
class RunRecord:
    engine: str
    model_tag: str
    quant: str
    prompt_name: str
    run_index: int
    warmup: bool
    ttft_ms: float | None
    total_ms: float
    prompt_tokens: int | None
    cached_tokens: int | None
    prefill_tokens: int | None
    prefill_ms: float | None
    prefill_tps: float | None
    gen_tokens: int | None
    decode_ms: float | None
    decode_tps: float | None
    client_decode_tps: float | None
    finish_reason: str | None
    rss_anon_mib: float | None
    rss_file_mib: float | None
    peak_rss_mib: float | None
    output_text: str
    gpu_layers: int | None = None  # llama.cpp -ngl for this run (None = not set / Ollama decides)
    vram_used_mib: float | None = None  # nvidia-smi memory.used after the request (None = no NVIDIA GPU)

    @classmethod
    def build(
        cls, *, engine: str, model_tag: str, quant: str, prompt_name: str, run_index: int,
        warmup: bool, m: Measurement, mem: ProcessMemory | None,
        gpu_layers: int | None = None, vram_mib: float | None = None,
    ) -> RunRecord:
        return cls(
            engine=engine, model_tag=model_tag, quant=quant, prompt_name=prompt_name,
            run_index=run_index, warmup=warmup,
            ttft_ms=_r(m.ttft_ms), total_ms=round(m.total_ms, 1),
            prompt_tokens=m.prompt_tokens, cached_tokens=m.cached_tokens, prefill_tokens=m.prefill_tokens,
            prefill_ms=_r(m.prefill_ms), prefill_tps=_r(m.prefill_tps),
            gen_tokens=m.gen_tokens, decode_ms=_r(m.decode_ms), decode_tps=_r(m.decode_tps),
            client_decode_tps=_r(m.client_decode_tps), finish_reason=m.finish_reason,
            rss_anon_mib=_r(mem.rss_anon_mib) if mem else None,
            rss_file_mib=_r(mem.rss_file_mib) if mem else None,
            peak_rss_mib=_r(mem.peak_rss_mib) if mem else None,
            output_text=m.text,
            gpu_layers=gpu_layers,
            vram_used_mib=_r(vram_mib),
        )


def _r(x: float | None, nd: int = 2) -> float | None:
    return None if x is None else round(x, nd)


def _median(values: Sequence[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    return round(statistics.median(clean), 2) if clean else None


SUMMARY_FIELDS = [
    "engine", "quant", "gpu_layers", "prompt_name", "n_runs",
    "median_ttft_ms", "median_prefill_tps", "median_decode_tps", "median_client_decode_tps",
    "median_total_ms", "median_prompt_tokens", "median_gen_tokens",
    "max_cached_tokens", "max_peak_rss_mib", "median_rss_anon_mib", "median_rss_file_mib",
    "max_vram_used_mib",
]


def summarise(records: Sequence[RunRecord]) -> list[dict[str, object]]:
    """Median per (engine, quant, gpu_layers, prompt), warm-up runs excluded.

    Median, not mean: one slow run (a background task, a page fault storm) moves the mean
    but barely moves the median.
    """
    groups: dict[tuple[str, str, int | None, str], list[RunRecord]] = {}
    for r in records:
        if not r.warmup:
            groups.setdefault((r.engine, r.quant, r.gpu_layers, r.prompt_name), []).append(r)
    rows = []
    for (engine, quant, gpu_layers, prompt), rs in groups.items():
        cached = [r.cached_tokens for r in rs if r.cached_tokens is not None]
        peaks = [r.peak_rss_mib for r in rs if r.peak_rss_mib is not None]
        vram = [r.vram_used_mib for r in rs if r.vram_used_mib is not None]
        rows.append({
            "engine": engine, "quant": quant, "gpu_layers": gpu_layers, "prompt_name": prompt,
            "n_runs": len(rs),
            "median_ttft_ms": _median([r.ttft_ms for r in rs]),
            "median_prefill_tps": _median([r.prefill_tps for r in rs]),
            "median_decode_tps": _median([r.decode_tps for r in rs]),
            "median_client_decode_tps": _median([r.client_decode_tps for r in rs]),
            "median_total_ms": _median([r.total_ms for r in rs]),
            "median_prompt_tokens": _median([r.prompt_tokens for r in rs]),
            "median_gen_tokens": _median([r.gen_tokens for r in rs]),
            "max_cached_tokens": max(cached) if cached else None,
            "max_peak_rss_mib": max(peaks) if peaks else None,
            "median_rss_anon_mib": _median([r.rss_anon_mib for r in rs]),
            "median_rss_file_mib": _median([r.rss_file_mib for r in rs]),
            "max_vram_used_mib": max(vram) if vram else None,
        })
    return rows


def write_results(out_dir: Path, meta: dict, records: Sequence[RunRecord]) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = summarise(records)
    paths = {"json": out_dir / "results.json", "runs_csv": out_dir / "runs.csv", "summary_csv": out_dir / "summary.csv"}

    paths["json"].write_text(json.dumps(
        {"meta": meta, "summary": summary, "runs": [asdict(r) for r in records]}, indent=2, ensure_ascii=False,
    ), encoding="utf-8")

    run_fields = [f for f in RunRecord.__dataclass_fields__ if f != "output_text"]  # text lives in JSON
    with paths["runs_csv"].open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=run_fields, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow(asdict(r))

    with paths["summary_csv"].open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SUMMARY_FIELDS)
        w.writeheader()
        w.writerows(summary)
    return paths








def format_summary_table(summary: Sequence[dict[str, object]]) -> str:
    cols = [("engine", 8), ("quant", 7), ("gpu_layers", 4), ("prompt_name", 6), ("n_runs", 2),
            ("median_ttft_ms", 9), ("median_prefill_tps", 9), ("median_decode_tps", 8),
            ("max_peak_rss_mib", 9), ("max_vram_used_mib", 9)]
    heads = ["engine", "quant", "ngl", "prompt", "n", "TTFT ms", "prefill/s", "decode/s", "peak MiB", "VRAM MiB"]
    line = "  ".join(h.ljust(w) for h, (_, w) in zip(heads, cols))
    out = [line, "-" * len(line)]
    for row in summary:
        out.append("  ".join(str(row.get(k, "") if row.get(k) is not None else "-").ljust(w) for k, w in cols))
    return "\n".join(out)