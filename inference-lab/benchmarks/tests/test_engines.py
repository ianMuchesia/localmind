"""Engine helpers that don't need a running server."""

from pathlib import Path

import pytest

from localbench.config import RunSettings
from localbench.engines import EngineError, LlamaCppServer, build_messages, find_llama_server

SETTINGS = RunSettings(runs=5, warmup_runs=1, max_tokens=128, temperature=0.0, seed=42, ctx_size=4096,
                       threads=4, batch_size=512, ubatch_size=512, timeout_s=600, llamacpp_port=8080)


def test_nonce_comes_first_to_defeat_prefix_cache():
    a = build_messages("You are helpful.", "Hi", "aaaa1111")
    b = build_messages("You are helpful.", "Hi", "bbbb2222")
    assert a[0]["content"].startswith("Request aaaa1111.")
    assert a[0]["content"] != b[0]["content"]  # differs right at the start
    assert a[1] == b[1] == {"role": "user", "content": "Hi"}


def test_llama_server_flags_match_ollama_runner():
    """Same settings as Ollama's bundled runner, otherwise the engine comparison is unfair."""
    cmd = LlamaCppServer(Path("llama-server"), Path("model.gguf"), SETTINGS, Path("x.log")).command()
    flags = dict(zip(cmd[1::2], cmd[2::2]))
    assert flags["--ctx-size"] == "4096"
    assert flags["--parallel"] == "1"
    assert flags["--threads"] == "4"
    assert flags["--batch-size"] == "512"
    assert flags["--ubatch-size"] == "512"
    assert flags["--host"] == "127.0.0.1"  # never exposed on the network


def test_find_llama_server_in_nested_release_folder(tmp_path):
    nested = tmp_path / "build" / "bin"
    nested.mkdir(parents=True)
    (nested / "llama-server.exe").write_bytes(b"")
    assert find_llama_server(tmp_path) == nested / "llama-server.exe"


def test_find_llama_server_missing_is_clear_error(tmp_path):
    with pytest.raises(EngineError, match="LLAMACPP_BIN_DIR"):
        find_llama_server(tmp_path)
