# LOCALMIND — Architecture

> Conceptual target architecture. Components are added phase by phase; not everything runs in Kubernetes from day one. Implemented status is tracked in [README.md](README.md).

## Layers

```
 ┌──────────────────────────────────────────────────────────────┐
 │  LibreChat            user interface · conversations          │  Phase 6
 ├──────────────────────────────────────────────────────────────┤
 │  Traefik              reverse proxy · routing · ingress       │  Phase 6/7
 ├──────────────────────────────────────────────────────────────┤
 │  LiteLLM Gateway      one OpenAI-compatible API · routing ·   │  Phase 6
 │                       auth · limits · usage (local providers) │
 ├───────────────────────────────┬──────────────────────────────┤
 │  LOCALMIND App (FastAPI)      │  Inference engines           │
 │   ├ RAG engine (Chroma/FAISS) │   ├ Ollama        (Phase 1)  │
 │   ├ Custom state machine      │   └ llama.cpp     (Phase 1)  │
 │   ├ LangGraph (comparison)    │                              │
 │   ├ Hermes (integration)      │                              │
 │   └ Search adapter → SearXNG  │                              │
 ├───────────────────────────────┴──────────────────────────────┤
 │  Docker Compose → Kubernetes (kind) · Helm · MetalLB/Longhorn │  Phase 7
 ├──────────────────────────────────────────────────────────────┤
 │  OpenTelemetry · structured logs · security tests             │  Phase 8
 └──────────────────────────────────────────────────────────────┘
```

## Boundaries (the decisions that matter)

1. **Inference server ≠ inference gateway.** Ollama and llama.cpp *execute* models. LiteLLM *routes* to them behind one API. Nothing above the gateway knows which engine served a request.
2. **One orchestration authority.** The LOCALMIND app owns orchestration. LibreChat is a UI, not a second orchestrator. LangGraph and Hermes are evaluated against the custom state machine, not stacked on top of it.
3. **Retrieved content is data, never instructions.** Documents and web pages are untrusted input to the model.
4. **Tools are controlled and read-only.** No shell, no unrestricted DB, no financial systems.
5. **Experiments stay out of the app.** `*-lab/` folders are experiments; `app/` is the product.

## Phase 1 view (current)

```
 benchmark.py ──HTTP──► Ollama  (:11434)  ──┐
             └─HTTP──► llama-server (:8080) ──┴─► same GGUF file on disk
                                                  (Qwen2.5-3B-Instruct Q4_K_M / Q8_0)
```

Both engines load **byte-identical GGUF weights**, so any difference measured is the engine, not the model. See [ADR-0001](docs/decisions/0001-phase1-inference-engines-and-model.md).
