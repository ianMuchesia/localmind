# LOCALMIND

**A self-hosted enterprise AI platform for document intelligence, knowledge retrieval, web research and autonomous task execution — built entirely on open-weight models and infrastructure we control.**

No OpenAI API. No Anthropic API. No Gemini API. No managed vector databases. No cloud ML inference services.

The scenario: a simulated East African fintech company (internet & mobile banking, payment integrations, incident reports, database procedures). An engineer asks LOCALMIND a question; it retrieves internal documentation, searches the web when appropriate, and delegates complex investigations to an agent — with real execution traces.

## Status

This is an engineering project built incrementally, with evidence. Each module states honestly whether it is **not started**, **in progress** or **measured/verified**.

| Phase | Module | Status |
|---|---|---|
| 1 | [inference-lab/](inference-lab/) — Ollama, llama.cpp, GGUF benchmarks | ✅ measured — [Experiment 001](docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md) |
| 2 | [gpu-and-quantization-lab/](gpu-and-quantization-lab/) — CUDA, GPTQ/AWQ, batching | ✅ done — Experiments [002](docs/experiments/002-cpu-vs-gpu-ollama-t4.md) (CPU vs T4), [003](docs/experiments/003-partial-gpu-offload-ngl.md) (partial offload), [004](docs/experiments/004-batching-t4.md) (batching), [005](docs/experiments/005-gptq-awq-fp16-vllm-t4.md) (GPTQ/AWQ on vLLM), [006](docs/experiments/006-tensor-parallelism-2x-t4.md) (tensor parallelism) |
| 3 | [rag-engine/](rag-engine/) — embeddings, ChromaDB/FAISS, evaluation | ✅ works, a few owed items in [PROGRESS.md](PROGRESS.md) |
| 4 | [agent-runtime/](agent-runtime/) — custom state machine, LangGraph, Hermes | ✅ done, three engines compared — [Experiment 008](docs/experiments/008-three-engines-60-new-requests.md) |
| 5 | [search-engine/](search-engine/) — SearXNG | ✅ done — [notes](docs/interview-notes/phase5-web-search-notes.md) |
| 6 | [platform-gateway/](platform-gateway/) — LiteLLM, LibreChat, Traefik | 🟡 in progress: LiteLLM and the [app/](app/) API work, LibreChat is next |
| 7 | [infrastructure/](infrastructure/) — Docker, Kubernetes, Helm | ⚪ not started |
| 8 | [observability-security/](observability-security/) — OpenTelemetry, failure engineering | ⚪ not started |

## Documents

- [ARCHITECTURE.md](ARCHITECTURE.md) — system layers and boundaries
- [ROADMAP.md](ROADMAP.md) — phases and milestones
- [docs/decisions/](docs/decisions/) — Architecture Decision Records
- [PROGRESS.md](PROGRESS.md) — live progress log

## Principles

- Every major decision has an ADR. Every benchmark has a reproducible procedure. Every failed experiment has a failure report.
- Measured results are kept separate from theoretical expectations. No fabricated numbers.
- Custom implementations come before frameworks, so the framework can be evaluated against something.
- All data is synthetic. No real company code, documents or customer information.
