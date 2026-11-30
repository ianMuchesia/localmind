# ADR-0001: Phase 1 inference engines, model and quantization levels

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** project owner (approved), implementation engineer (proposed)

## Context

Phase 1 must compare two local inference engines — Ollama and llama.cpp — and the effect of quantization. Constraints measured on the first machine (Windows work laptop):

- CPU only: Intel i7-8650U, 4 cores / 8 threads. Integrated Intel UHD 620, **no CUDA**.
- 15.8 GB RAM total, but only ~4 GB free during normal work use.
- ~46 GB free disk.
- Ollama 0.40.18 already installed with `qwen2.5:3b` (Q4_K_M).

A comparison is only meaningful if one variable changes at a time.

## Decision

1. **Model:** Qwen2.5-3B-Instruct (3.1B parameters, 32k context, open weights).
2. **Quantization levels:** Q4_K_M (~4.5 bits/weight, 1.9 GB) and Q8_0 (~8.5 bits/weight, ~3.3 GB), both pulled from the Ollama registry.
3. **Engines:** Ollama (HTTP API :11434) and llama.cpp `llama-server` (HTTP API :8080), prebuilt CPU binaries.
4. **Shared weights:** llama.cpp loads the **same GGUF blob files that Ollama stored**, so both engines run byte-identical weights. Engine comparisons hold model + quant fixed; quant comparisons hold model + engine fixed.

## Alternatives considered

| Option | Why not (for now) |
|---|---|
| A 7B/8B model | Q4 needs ~5 GB RAM; with ~4 GB free on the work laptop it would swap and produce meaningless numbers. Revisit on the home machine. |
| A 0.5B/1.5B model | Fits easily but output quality is too poor to judge quality differences between quants. |
| Downloading GGUF separately from Hugging Face for llama.cpp | Would introduce a second source and risk subtly different files; sharing Ollama's blobs guarantees identity. |
| Building llama.cpp from source | More control (CPU flags), but needs a C++ toolchain on a company machine. Prebuilt binaries are fine for Phase 1; building from source is a candidate for the Parrot OS machine. |

## Consequences

- ✅ Clean, controlled comparisons; small enough to run on a laptop.
- ✅ No new download source; one model family across engines.
- ⚠️ Results on a 4-core laptop CPU do not generalise to servers or GPUs — that is Phase 2.
- ⚠️ Ollama's blob paths are an internal detail of Ollama and may change between versions; the benchmark resolves them at runtime rather than hard-coding them.
- ⚠️ Ollama bundles its own llama.cpp-derived runtime at a different version than our standalone llama.cpp, so "engine" differences include version differences. This is recorded with every result.
