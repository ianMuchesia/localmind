# LOCALMIND — Roadmap

Full rationale: [PLAN.md](PLAN.md). Live status: [PROGRESS.md](PROGRESS.md).

## Schedule (interview process starts 7 Dec 2026)

| Period | Objective | Evidence |
|---|---|---|
| Nov 30 – Dec 1 | Ollama, llama.cpp, GGUF | Running local models and benchmarks |
| Dec 2 | CUDA, VRAM, quantization | CPU/GPU comparisons and experiments |
| Dec 3 | RAG, embeddings, ChromaDB, FAISS | Working retrieval pipeline and evaluation |
| Dec 4 | Custom state machine, LangGraph | Working orchestration and execution traces |
| Dec 5 | SearXNG, LiteLLM, LibreChat | Integrated local platform |
| Dec 6 | Docker, Kubernetes fundamentals | Working containers and Kubernetes deployment |
| Dec 7 → | Interview-specific preparation | Demonstrations and mock interviews |

Hermes, Helm, Traefik, MetalLB, Longhorn, GPTQ, AWQ and multi-GPU get targeted experiments; core requirements come first.

## Phases and deliverables

| Phase | Deliverable | Key evidence |
|---|---|---|
| 1 Local inference lab | `inference-lab/` | Ollama vs llama.cpp on identical GGUF; Q4_K_M vs Q8_0; JSON/CSV results |
| 2 Quantization & GPU lab | `gpu-and-quantization-lab/` | CUDA diagnostics (Colab), GPTQ/AWQ, batching, tensor-parallelism notes |
| 3 RAG engine | `rag-engine/` | 100–200 synthetic docs, Chroma + FAISS, gold-set precision/recall, reranking, failure cases, framework comparison |
| 4 Agent runtime | `agent-runtime/` | Custom state machine (RECEIVED→…→DONE), LangGraph rebuild, Hermes integration, comparison |
| 5 Search | `search-engine/` | SearXNG, adapter, extraction, prompt-injection defences |
| 6 Gateway & UI | `platform-gateway/` | LiteLLM aliases/routing/failover, LibreChat |
| 7 Infrastructure | `infrastructure/` | Compose → kind, namespaces, limits, taints, Helm, Traefik, MetalLB, Longhorn |
| 8 Observability & security | `observability-security/` | OpenTelemetry traces, deliberate failures, security tests |
| Final | `DEMO.md` | Reproducible M-Pesa callback investigation demo with real traces |

## Milestone 001 — Local Inference Infrastructure ✅ (2026-12-01)

- [x] Machine inspection (Windows work machine)
- [x] Machine inspection (Parrot OS home machine)
- [x] Repo skeleton, README, ARCHITECTURE, ROADMAP, .env.example, ADR-0001
- [x] llama.cpp installed (b12864, both machines)
- [x] Benchmark script for Ollama + llama.cpp → JSON/CSV, with tests (38 unit tests)
- [x] Measured run: engine comparison + Q4_K_M vs Q8_0
- [x] Analysis: [Experiment 001](docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md)

## Milestone 002 — Quantization & GPU lab (next)
