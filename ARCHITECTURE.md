# LOCALMIND — Architecture

> Conceptual target architecture. Components are added phase by phase; not everything runs in Kubernetes from day one. Implemented status is tracked in [README.md](README.md).

## Layers

```
 ┌──────────────────────────────────────────────────────────────┐
 │  LibreChat            user interface · conversations          │  Phase 6
 └───────┬──────────────────────────────────────┬───────────────┘
         │ agent                                │ plain chat
 ┌───────▼───────────────────────┐              │
 │  LOCALMIND App (FastAPI)      │              │                  Phase 6
 │   ├ Custom state machine      │              │                  Phase 4
 │   ├ RAG engine                │              │                  Phase 3
 │   ├ Search adapter → SearXNG  │              │                  Phase 5
 │   └ Saved runs → Postgres     │              │
 └───────┬───────────────────────┘              │
         │ chat calls                           │
 ┌───────▼──────────────────────────────────────▼───────────────┐
 │  LiteLLM Gateway      one OpenAI-compatible API · routing ·   │  Phase 6
 │                       key · timeouts (local providers only)   │
 └───────┬──────────────────────────────────────────────────────┘
 ┌───────▼──────────────────────────────────────────────────────┐
 │  Inference engines    Ollama · llama.cpp                      │  Phase 1
 └──────────────────────────────────────────────────────────────┘

 Around all of it: Docker Compose → Kubernetes (kind) · Helm · Traefik ·
 MetalLB/Longhorn (Phase 7), OpenTelemetry · security tests (Phase 8)
```

LiteLLM never calls the app: the app is a client of LiteLLM. Embeddings still go from the app directly to Ollama. LangGraph and Hermes were compared with our state machine in Phase 4 and are not in this path.

## Boundaries (the decisions that matter)

1. **Inference server ≠ inference gateway.** Ollama and llama.cpp *execute* models. LiteLLM *routes* to them behind one API. Nothing above the gateway knows which engine served a request.
2. **One orchestration authority.** The LOCALMIND app owns orchestration. LibreChat is a UI, not a second orchestrator. LangGraph and Hermes are evaluated against the custom state machine, not stacked on top of it.
3. **Retrieved content is data, never instructions.** Documents and web pages are untrusted input to the model.
4. **Tools are controlled and read-only.** No shell, no unrestricted DB, no financial systems.
5. **Experiments stay out of the app.** `*-lab/` folders are experiments; `app/` is the product.

## Phase 1 view

```
 benchmark.py ──HTTP──► Ollama  (:11434)  ──┐
             └─HTTP──► llama-server (:8080) ──┴─► same GGUF file on disk
                                                  (Qwen2.5-3B-Instruct Q4_K_M / Q8_0)
```

Both engines load **byte-identical GGUF weights**, so any difference measured is the engine, not the model. See [ADR-0001](docs/decisions/0001-phase1-inference-engines-and-model.md).
