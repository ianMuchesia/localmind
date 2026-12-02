"""Unit tests for batchbench's maths (no server needed).
Run from the repo root with the localbench venv:
  inference-lab/benchmarks/.venv/bin/python -m pytest gpu-and-quantization-lab/batch-inference -q
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "inference-lab" / "benchmarks"))

from batchbench import parse_slots, summarise, summarise_round  # noqa: E402
from localbench.metrics import Measurement  # noqa: E402


def _m(decode_ms: float, ttft_ms: float = 100.0, gen: int = 100) -> Measurement:
    return Measurement(ttft_ms=ttft_ms, total_ms=ttft_ms + decode_ms, prompt_tokens=60, cached_tokens=4,
                       prefill_tokens=56, prefill_ms=50.0, gen_tokens=gen, decode_ms=decode_ms,
                       finish_reason="length", text="x")


def test_throughput_counts_all_users_over_wall_time():
    # 4 users x 100 tokens finished in 2 s of wall time -> 200 tok/s total
    r = summarise_round(4, 1, False, 2.0, [_m(1900.0)] * 4, None)
    assert r.total_gen_tokens == 400
    assert r.throughput_tps == pytest.approx(200.0)


def test_per_user_speed_and_worst_case():
    ms = [_m(1000.0), _m(2000.0, ttft_ms=300.0), _m(1000.0)]  # 100, 50, 100 tok/s
    r = summarise_round(3, 1, False, 2.5, ms, 2200.0)
    assert r.per_user_decode_tps_median == pytest.approx(100.0)
    assert r.per_user_decode_tps_min == pytest.approx(50.0)
    assert r.ttft_ms_max == pytest.approx(300.0)
    assert r.vram_used_mib == 2200.0


def test_summary_excludes_warmup_and_compares_to_first_slot_count():
    rounds = [
        summarise_round(1, 0, True, 10.0, [_m(9000.0)], None),          # warm-up: ignored
        summarise_round(1, 1, False, 2.0, [_m(1900.0)], None),          # 50 tok/s
        summarise_round(4, 1, False, 2.5, [_m(2400.0)] * 4, None),      # 160 tok/s
    ]
    rows = {r["slots"]: r for r in summarise(rounds)}
    assert rows[1]["n_rounds"] == 1
    assert rows[1]["throughput_tps"] == pytest.approx(50.0)
    assert rows[4]["throughput_vs_first"] == pytest.approx(3.2)


def test_parse_slots():
    assert parse_slots("1,2,4,8") == [1, 2, 4, 8]
    with pytest.raises(ValueError):
        parse_slots("0,2")
    with pytest.raises(ValueError):
        parse_slots("")
