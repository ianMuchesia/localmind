"""Load the benchmark configuration (config.toml + environment overrides)."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """The configuration file is missing a value or has an invalid one."""


@dataclass(frozen=True)
class ModelSpec:
    ollama_tag: str  # e.g. "qwen2.5:3b" — Ollama resolves this to a GGUF blob on disk
    quant: str  # e.g. "Q4_K_M" — label only; the real quant type is read from the engine


@dataclass(frozen=True)
class RunSettings:
    runs: int
    warmup_runs: int
    max_tokens: int
    temperature: float
    seed: int
    ctx_size: int
    threads: int
    batch_size: int
    ubatch_size: int
    timeout_s: float
    llamacpp_port: int
    # llama.cpp only: how many of the model's layers go to the GPU (-ngl). None = don't pass the flag
    # (llama.cpp's own default). 0 = all on CPU; a number >= the layer count (e.g. 99) = all on GPU.
    n_gpu_layers: int | None = None
    # llama.cpp only: number of parallel slots (requests served at the same time, batched together).
    # llama-server splits --ctx-size across slots, so callers pass ctx_size = per-slot ctx x slots.
    parallel: int = 1


@dataclass(frozen=True)
class BenchConfig:
    run: RunSettings
    models: tuple[ModelSpec, ...]
    system_prompt: str
    prompts: dict[str, str]  # name -> user prompt text
    ollama_base_url: str
    llamacpp_bin_dir: Path
    machine_label: str


def _require(table: dict, key: str, where: str) -> object:
    if key not in table:
        raise ConfigError(f"missing '{key}' in [{where}]")
    return table[key]


def load_config(path: Path, env: dict[str, str] | None = None) -> BenchConfig:
    """Parse config.toml. Machine-specific values come from the environment (see .env.example)."""
    env = dict(os.environ) if env is None else env
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {path}") from exc

    r = data.get("run", {})
    run = RunSettings(
        runs=int(_require(r, "runs", "run")),
        warmup_runs=int(r.get("warmup_runs", 1)),
        max_tokens=int(_require(r, "max_tokens", "run")),
        temperature=float(r.get("temperature", 0.0)),
        seed=int(r.get("seed", 42)),
        ctx_size=int(_require(r, "ctx_size", "run")),
        threads=int(_require(r, "threads", "run")),
        batch_size=int(r.get("batch_size", 512)),
        ubatch_size=int(r.get("ubatch_size", 512)),
        timeout_s=float(r.get("timeout_s", 600)),
        llamacpp_port=int(env.get("LLAMACPP_PORT", r.get("llamacpp_port", 8080))),
    )
    if run.runs < 1 or run.warmup_runs < 0 or run.max_tokens < 1:
        raise ConfigError("runs must be >= 1, warmup_runs >= 0, max_tokens >= 1")

    models = tuple(
        ModelSpec(ollama_tag=str(_require(m, "ollama_tag", "models")), quant=str(_require(m, "quant", "models")))
        for m in data.get("models", [])
    )
    if not models:
        raise ConfigError("no [[models]] defined")

    p = dict(data.get("prompts", {}))
    system_prompt = str(p.pop("system", ""))
    prompts = {name: str(text) for name, text in p.items()}
    if not prompts:
        raise ConfigError("no prompts defined in [prompts]")

    return BenchConfig(
        run=run,
        models=models,
        system_prompt=system_prompt,
        prompts=prompts,
        ollama_base_url=env.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
        llamacpp_bin_dir=Path(env.get("LLAMACPP_BIN_DIR", "./inference-lab/llama-cpp/bin")),
        machine_label=env.get("BENCH_MACHINE_LABEL", "unlabelled"),
    )