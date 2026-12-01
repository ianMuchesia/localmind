"""GPU additions (block 2.3): -ngl flag, --gpu-layers parsing, nvidia-smi parsing, grouping by layers."""

from dataclasses import replace
from pathlib import Path

import pytest

from localbench.__main__ import parse_gpu_layers
from localbench.engines import LlamaCppServer
from localbench.metrics import Measurement
from localbench.report import RunRecord, summarise
from localbench.sysinfo import gpu_memory_used_mib, parse_gpu_inventory, parse_gpu_memory_used
from tests.test_engines import SETTINGS


def _cmd(settings):
    return LlamaCppServer(Path("llama-server"), Path("m.gguf"), settings, Path("x.log")).command()


def test_ngl_flag_absent_by_default():
    """Laptop runs must keep llama.cpp's own default: no flag at all."""
    assert "--n-gpu-layers" not in _cmd(SETTINGS)


@pytest.mark.parametrize("n", [0, 18, 99])
def test_ngl_flag_passed_when_set(n):
    cmd = _cmd(replace(SETTINGS, n_gpu_layers=n))
    assert cmd[cmd.index("--n-gpu-layers") + 1] == str(n)


def test_parse_gpu_layers_keeps_order():
    assert parse_gpu_layers("0, 9,18,27 ,99") == [0, 9, 18, 27, 99]


def test_parse_gpu_layers_empty_means_one_default_run():
    assert parse_gpu_layers("") == [None]


@pytest.mark.parametrize("bad", ["-1", "abc"])
def test_parse_gpu_layers_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        parse_gpu_layers(bad)


def test_gpu_memory_sums_all_gpus():
    # T4 x2 with GPU 1 hidden: model on GPU 0, idle GPU 1
    assert parse_gpu_memory_used("2191\n3\n") == 2194.0


def test_gpu_inventory():
    gpus = parse_gpu_inventory("0, Tesla T4, 580.82.07, 15360\n1, Tesla T4, 580.82.07, 15360\n")
    assert len(gpus) == 2
    assert gpus[0] == {"index": 0, "name": "Tesla T4", "driver": "580.82.07", "memory_total_mib": 15360.0}


def test_no_nvidia_gpu_returns_none(monkeypatch):
    monkeypatch.setattr("localbench.sysinfo.shutil.which", lambda _: None)
    assert gpu_memory_used_mib() is None


def _rec(ngl, i, decode_ms, vram):
    m = Measurement(ttft_ms=50.0, total_ms=2000.0, prompt_tokens=67, cached_tokens=4, prefill_tokens=63,
                    prefill_ms=40.0, gen_tokens=128, decode_ms=decode_ms, finish_reason="length", text="x")
    return RunRecord.build(engine="llamacpp", model_tag="qwen2.5:3b", quant="Q4_K_M", prompt_name="short",
                           run_index=i, warmup=False, m=m, mem=None, gpu_layers=ngl, vram_mib=vram)


def test_summary_has_one_row_per_gpu_layers_setting():
    rows = summarise([_rec(0, 1, 12800.0, 300), _rec(0, 2, 12800.0, 300),
                      _rec(99, 1, 1600.0, 2200), _rec(99, 2, 1600.0, 2250)])
    by_ngl = {r["gpu_layers"]: r for r in rows}
    assert set(by_ngl) == {0, 99}
    assert by_ngl[0]["median_decode_tps"] == pytest.approx(10.0)
    assert by_ngl[99]["median_decode_tps"] == pytest.approx(80.0)
    assert by_ngl[99]["max_vram_used_mib"] == 2250
