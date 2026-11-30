# inference-lab — Phase 1

**Status:** 🟡 in progress (Milestone 001)

Goal: run the same open-weight model through two independent local inference engines and measure them with a reproducible benchmark that emits JSON + CSV.

| Folder | Contents |
|---|---|
| `ollama/` | Ollama notes and config |
| `llama-cpp/` | llama.cpp notes; `bin/` holds prebuilt binaries (git-ignored) |
| `models/` | Model notes only — weights are never committed |
| `benchmarks/` | Benchmark scripts |
| `results/` | Raw measured results (JSON/CSV) + hardware snapshots |

Decision record: [ADR-0001](../docs/decisions/0001-phase1-inference-engines-and-model.md).
