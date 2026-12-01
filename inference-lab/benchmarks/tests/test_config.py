"""Config loading: the experiment (config.toml) vs the machine (environment variables)."""

from pathlib import Path

import pytest

from localbench.config import ConfigError, load_config

REAL_CONFIG = Path(__file__).resolve().parents[1] / "config.toml"

MINIMAL = """
[run]
runs = 3
max_tokens = 64
ctx_size = 2048
threads = 4

[[models]]
ollama_tag = "qwen2.5:3b"
quant = "Q4_K_M"

[prompts]
system = "sys"
short = "hello"
"""


def _write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_config_loads_and_matches_adr_0001():
    cfg = load_config(REAL_CONFIG, env={})
    assert [m.quant for m in cfg.models] == ["Q4_K_M", "Q8_0"]
    assert set(cfg.prompts) == {"short", "long"}
    assert cfg.run.temperature == 0.0  # no sampling randomness in a benchmark


def test_defaults_and_system_prompt_split(tmp_path):
    cfg = load_config(_write(tmp_path, MINIMAL), env={})
    assert cfg.run.warmup_runs == 1
    assert cfg.run.llamacpp_port == 8080
    assert cfg.system_prompt == "sys"
    assert cfg.prompts == {"short": "hello"}  # 'system' is not a benchmark prompt
    assert cfg.machine_label == "unlabelled"


def test_environment_overrides_machine_settings(tmp_path):
    env = {
        "OLLAMA_BASE_URL": "http://10.0.0.5:11434/",
        "LLAMACPP_PORT": "9090",
        "BENCH_MACHINE_LABEL": "windows-work",
        "LLAMACPP_BIN_DIR": "/opt/llama",
    }
    cfg = load_config(_write(tmp_path, MINIMAL), env=env)
    assert cfg.ollama_base_url == "http://10.0.0.5:11434"  # trailing slash removed
    assert cfg.run.llamacpp_port == 9090
    assert cfg.machine_label == "windows-work"
    assert cfg.llamacpp_bin_dir == Path("/opt/llama")


def test_missing_required_value(tmp_path):
    with pytest.raises(ConfigError, match="runs"):
        load_config(_write(tmp_path, MINIMAL.replace("runs = 3\n", "")), env={})


def test_invalid_values_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, MINIMAL.replace("runs = 3", "runs = 0")), env={})


def test_no_models_rejected(tmp_path):
    text = MINIMAL.replace('[[models]]\nollama_tag = "qwen2.5:3b"\nquant = "Q4_K_M"\n', "")
    with pytest.raises(ConfigError, match="models"):
        load_config(_write(tmp_path, text), env={})


def test_no_prompts_rejected(tmp_path):
    with pytest.raises(ConfigError, match="prompts"):
        load_config(_write(tmp_path, MINIMAL.replace('short = "hello"\n', "")), env={})


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml", env={})
