"""Unit tests for vllmbench (no GPU, no vLLM needed).
Run from the repo root with the localbench venv:
  inference-lab/benchmarks/.venv/bin/python -m pytest gpu-and-quantization-lab/vllm-quant -q
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vllmbench import VllmServer, log_highlights, make_run, parse_list, summarise  # noqa: E402
from localbench.metrics import Measurement  # noqa: E402  (path added by vllmbench)


def _m(ttft_ms: float = 100.0, total_ms: float = 1100.0, gen: int = 101) -> Measurement:
    return Measurement(ttft_ms=ttft_ms, total_ms=total_ms, prompt_tokens=60, cached_tokens=0,
                       prefill_tokens=60, prefill_ms=None, gen_tokens=gen, decode_ms=None,
                       finish_reason="length", text="x")


def _srv() -> VllmServer:
    return VllmServer("Qwen/Qwen2.5-3B-Instruct-AWQ", 8000, 4096, 0.9, 42, 128, 0.0, 600, Path("x.log"))


def test_command_forces_fp16_and_disables_prefix_cache():
    cmd = _srv().command()
    assert "Qwen/Qwen2.5-3B-Instruct-AWQ" in cmd
    assert cmd[cmd.index("--dtype") + 1] == "float16"          # T4: no BF16
    assert "--no-enable-prefix-caching" in cmd
    assert cmd[cmd.index("--max-model-len") + 1] == "4096"
    assert cmd[cmd.index("--tensor-parallel-size") + 1] == "1"   # default: one GPU


def test_tensor_parallel_flag():
    srv = VllmServer("Qwen/Qwen2.5-3B-Instruct-GPTQ-Int4", 8000, 4096, 0.9, 42, 128, 0.0, 600, Path("x.log"), tp=2)
    cmd = srv.command()
    assert cmd[cmd.index("--tensor-parallel-size") + 1] == "2"


def test_summary_keeps_tp_sizes_apart():
    runs = [make_run("gptq", "r", "short", 1, False, _m(ttft_ms=100.0), None, tp=1),
            make_run("gptq", "r", "short", 1, False, _m(ttft_ms=300.0), None, tp=2)]
    rows = {r["tp"]: r for r in summarise(runs)}
    assert rows[1]["ttft_ms"] == pytest.approx(100.0)
    assert rows[2]["ttft_ms"] == pytest.approx(300.0)


def test_make_run_uses_client_clock():
    r = make_run("awq", "repo", "short", 1, False, _m(), 2500.0)
    assert r.decode_tps == pytest.approx(100.0)            # 100 tokens after the first in 1.0 s
    assert r.prefill_tps_approx == pytest.approx(600.0)    # 60 prompt tokens / 0.1 s TTFT


def test_summary_is_median_and_skips_warmup():
    runs = [make_run("gptq", "r", "short", 0, True, _m(ttft_ms=5000.0), None),   # warm-up: ignored
            make_run("gptq", "r", "short", 1, False, _m(ttft_ms=100.0), 3000.0),
            make_run("gptq", "r", "short", 2, False, _m(ttft_ms=300.0), 3100.0),
            make_run("gptq", "r", "short", 3, False, _m(ttft_ms=200.0), 3050.0)]
    (row,) = summarise(runs)
    assert row["n_runs"] == 3
    assert row["ttft_ms"] == pytest.approx(200.0)
    assert row["vram_used_mib"] == 3100.0


def test_parse_list_rejects_unknown_models():
    assert parse_list("gptq, awq", ["fp16", "gptq", "awq"]) == ["gptq", "awq"]
    with pytest.raises(ValueError):
        parse_list("gptq,int3", ["fp16", "gptq", "awq"])
    with pytest.raises(ValueError):
        parse_list(" , ")


def test_log_highlights_keeps_memory_and_kernel_lines():
    text = "INFO hello\nINFO Model loading took 2.1 GiB\nINFO Using AWQ kernel\nINFO GPU KV cache size: 300,000 tokens"
    assert log_highlights(text) == ["INFO Model loading took 2.1 GiB", "INFO Using AWQ kernel",
                                    "INFO GPU KV cache size: 300,000 tokens"]
