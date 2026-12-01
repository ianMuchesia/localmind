"""Summary maths and output files."""

import csv
import json

import pytest

from localbench.metrics import Measurement
from localbench.report import RunRecord, summarise, write_results
from localbench.sysinfo import ProcessMemory


def _rec(*, engine="ollama", quant="Q4_K_M", prompt="short", i=1, warmup=False, decode_ms=1000.0, cached=0):
    m = Measurement(ttft_ms=1000.0, total_ms=2000.0, prompt_tokens=67, cached_tokens=cached, prefill_tokens=67,
                    prefill_ms=1000.0, gen_tokens=10, decode_ms=decode_ms, finish_reason="length", text="answer")
    mem = ProcessMemory(rss_anon_mib=2000.0, rss_file_mib=16.0, peak_rss_mib=2100.0 + i)
    return RunRecord.build(engine=engine, model_tag="qwen2.5:3b", quant=quant, prompt_name=prompt,
                           run_index=i, warmup=warmup, m=m, mem=mem)


def test_warmup_runs_are_excluded():
    # warm-up is 10x slower (model load) — it must not touch the summary
    records = [_rec(i=0, warmup=True, decode_ms=10_000.0)] + [_rec(i=i) for i in range(1, 4)]
    (row,) = summarise(records)
    assert row["n_runs"] == 3
    assert row["median_decode_tps"] == pytest.approx(10.0)


def test_median_resists_one_outlier():
    # decode 10, 10, 1 tok/s -> median 10 (a mean would say 7)
    records = [_rec(i=1), _rec(i=2), _rec(i=3, decode_ms=10_000.0)]
    (row,) = summarise(records)
    assert row["median_decode_tps"] == pytest.approx(10.0)


def test_one_row_per_engine_quant_prompt():
    records = [_rec(), _rec(engine="llamacpp"), _rec(quant="Q8_0"), _rec(prompt="long"), _rec(i=2)]
    rows = summarise(records)
    assert len(rows) == 4
    assert {(r["engine"], r["quant"], r["prompt_name"]) for r in rows} == {
        ("ollama", "Q4_K_M", "short"), ("llamacpp", "Q4_K_M", "short"),
        ("ollama", "Q8_0", "short"), ("ollama", "Q4_K_M", "long"),
    }


def test_max_cached_tokens_shows_cache_was_defeated():
    rows = summarise([_rec(i=1, cached=3), _rec(i=2, cached=5)])
    assert rows[0]["max_cached_tokens"] == 5


def test_write_results_creates_three_files(tmp_path):
    records = [_rec(i=0, warmup=True), _rec(i=1), _rec(i=2)]
    paths = write_results(tmp_path / "run", {"machine_label": "test"}, records)

    data = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert data["meta"]["machine_label"] == "test"
    assert len(data["runs"]) == 3
    assert data["runs"][1]["output_text"] == "answer"  # full answers kept in JSON

    with paths["runs_csv"].open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3
    assert "output_text" not in rows[0]  # long text stays out of the CSV

    with paths["summary_csv"].open(encoding="utf-8") as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == 1 and summary[0]["n_runs"] == "2"
