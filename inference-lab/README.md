# inference-lab — Phase 1

**Status:** ✅ Milestone 001 complete — findings in [Experiment 001](../docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md), tool in [benchmarks/](benchmarks/README.md)

Goal: run the same open-weight model through two independent local inference engines and measure them with a reproducible benchmark that emits JSON + CSV.

| Folder | Contents |
|---|---|
| `ollama/` | Ollama notes and config |
| `llama-cpp/` | llama.cpp notes; `bin/` holds prebuilt binaries (git-ignored) |
| `models/` | Model notes only — weights are never committed |
| `benchmarks/` | Benchmark scripts |
| `results/` | Raw measured results (JSON/CSV) + hardware snapshots |

Decision record: [ADR-0001](../docs/decisions/0001-phase1-inference-engines-and-model.md).
