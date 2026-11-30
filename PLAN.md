# LOCALMIND — Master Plan

> Source: the original planning conversation (ChatGPT), preserved in full.
> This is the reference plan. Progress lives in [PROGRESS.md](PROGRESS.md). Rules for the implementing agent live in [CLAUDE.md](CLAUDE.md).

---

## 0. Why this project exists

The goal is something that, when walking into **Sybyl**, can be opened on a laptop: start the services, demonstrate the architecture, break something, diagnose it, explain the trade-offs and defend why particular engineering decisions were made.

Central learning strategy: **encounter the technology through a working system, not twenty disconnected definitions.**

- Claude Code (Opus) writes most of the implementation.
- The user inspects the architecture, runs commands, examines outputs, challenges implementation decisions, deliberately introduces failures and asks questions until they understand what is happening.
- **Condition:** we do not build a sophisticated-looking repository that cannot be explained. That is vibecoding and defeats the purpose.
- The project needs to give **engineering evidence**.

---

## Project: LOCALMIND

**A self-hosted enterprise AI platform for document intelligence, knowledge retrieval, web research and autonomous task execution.**

We simulate a financial technology company with internal technical documentation, operational procedures, API specifications, incident reports, SQL documentation and support knowledge.

An employee should be able to open LibreChat, ask a question, retrieve relevant internal documentation, search the web when appropriate, and delegate more complicated tasks to an AI agent.

The entire system runs on open-weight models and infrastructure we control.

**No OpenAI API. No Anthropic API. No Gemini API. No managed vector databases. No cloud ML inference services.**

We are not just building a chatbot. We are building the infrastructure underneath it.

Reference image: Kubernetes evolves as native AI infrastructure (Yatin T., LinkedIn) — https://www.linkedin.com/posts/yatintaluja_the-evolution-of-ai-on-kubernetes-kubernetes-activity-7435228350928920576-Ufw5

---

## 1. What we are actually building

| Layer | Component | Role |
|---|---|---|
| UI | **LibreChat** | User interface · conversations · model selection |
| Edge | **Traefik** | Reverse proxy · routing · ingress |
| Gateway | **LiteLLM Gateway** | Unified model interface · routing · authentication · limits |
| Inference | **Ollama** | Local model serving |
| Inference | **llama.cpp** | GGUF inference |
| Application | **LOCALMIND Application** | Python · FastAPI · orchestration · retrieval |
| Orchestration | **LangGraph** | Agent workflows |
| Orchestration | **Custom state machine** | Deterministic control |
| Retrieval | **RAG engine** | ChromaDB / FAISS |
| Agents | **Hermes** | Agent integration |
| Storage | **ChromaDB / FAISS** | Local vector retrieval |
| Search | **SearXNG** | Self-hosted web search |
| Platform | **Docker + Kubernetes** | Container lifecycle · orchestration · scaling · resource management |

*Conceptual architecture. Not every component must be deployed inside Kubernetes from day one.*

### Three key architectural decisions

1. **LiteLLM is a separate gateway**, not something automatically included in Ollama or LibreChat. We deploy it explicitly. It gives one OpenAI-compatible interface for local model providers, so the application and UI are not tightly coupled to a particular inference engine. Only local providers are configured.
2. **We implement our own state machine before introducing LangGraph.** Understand the mechanics of orchestration before adopting a framework that abstracts them. LangGraph then gives a comparison between our implementation and a mature graph-based framework.
3. **Hermes is an integration, not the foundation.** We examine its agent capabilities, tool execution and configuration, then compare its execution model with our own orchestration layer. Having three agent frameworks installed ≠ a sound architecture.

---

## 2. The actual use case

Simulated company: a **fintech organisation** with synthetic documentation. Its internal knowledge base covers internet banking, mobile banking, authentication, transaction processing, payment integrations, database procedures, deployment processes and incident resolution.

**Simple request:**
> "Why are transactions from a particular payment channel occasionally remaining in pending status?"

LOCALMIND should classify the request, retrieve relevant documentation, identify the associated database procedures, search approved external technical resources if necessary, and construct an answer with references.

**Complex request:**
> "Investigate the recurring transaction failures, identify possible causes from the incident reports, compare them against the integration documentation, and prepare an investigation report."

This is where the agent architecture matters. The system must decide which tools to invoke, whether retrieval is sufficient, whether external research is needed, whether to ask for more information, and when to stop.

- A **controlled set of tools** only. No unrestricted access to databases, shell commands or financial systems.
- **Synthetic data and read-only operations.**
- A realistic enterprise problem **without exposing Craft Silicon's internal code, documents, customer information or IP.**

---

## 3. How we cover the requirements

Keep visible the difference between *encountering* a technology, *implementing* it, and being able to *defend* it in an interview.

| Requirement | What LOCALMIND will demonstrate |
|---|---|
| Bachelor's degree / equivalent | Existing academic and practical background |
| Python | FastAPI application, ingestion, retrieval, orchestration and tests |
| Ollama | Local model serving and model management |
| llama.cpp | Direct GGUF inference and benchmarking |
| GGUF | Quantization, metadata, model loading and performance |
| GPTQ | Quantization format and execution comparison |
| AWQ | Quantization format and execution comparison |
| RAG | Document ingestion, chunking, embedding, retrieval and generation |
| LangChain / LlamaIndex | Framework integration and comparison |
| ChromaDB / FAISS | Local vector indexing and retrieval |
| Kubernetes | Deployments, namespaces, resources, taints and scheduling |
| Docker | Reproducible container builds and networking |
| Linux | Services, logs, permissions, shell scripting and systemd |
| CUDA | GPU memory, drivers, compatibility and inference |
| Agent frameworks | Hermes and LangGraph integration |
| Helm | Packaging Kubernetes deployments |
| LiteLLM | Self-hosted inference gateway |
| SearXNG | Search-augmented retrieval |
| Traefik | Routing and ingress |
| MetalLB / Longhorn | Kubernetes networking and persistent storage experiments |
| LibreChat | User-facing AI interface |
| Multi-GPU / batch inference | Inference experiments and performance analysis |
| Open-source contributions | Prepare a contribution-ready issue or patch; **do not claim a contribution until accepted/merged** |
| East African enterprise context | Synthetic fintech knowledge base based on realistic regional payment and banking workflows |

Correction to the original requirements assessment: there are more than twenty individual technologies/concepts once sub-requirements are separated. We will not pretend that installing a Helm chart = mastering Kubernetes, or that reading about GPTQ = deploying a GPTQ model.

**The distinction between theoretical familiarity and hands-on experience stays visible in the repository.**

---

## 4. Implementation phases

Eight phases. Order matters — later components depend on earlier ones.

### Phase 1 — Local inference laboratory (first priority)

Ref: Must-know Ollama commands — https://itsfoss.com/ollama-commands/

Start here, not with agents or Kubernetes. Two independent inference implementations:

- **Ollama** — first serving engine. Install on Parrot OS, download an appropriate open-weight model, expose its local API, write a Python client that sends requests and measures performance.
- **llama.cpp** — load a GGUF model directly, examine model configuration, understand quantization metadata, run inference independently of Ollama.

Experiment: use **comparable model weights and quantization levels** where available. Measure:
- time to first token
- generation speed
- memory usage
- prompt processing speed
- output quality

Benchmark script must produce **JSON and CSV** results — not screenshots of terminal output.

Inspect quantization changes, e.g. **Q4_K_M vs Q8_0** where the model has both.

Must be able to explain:
- why reducing weight precision reduces memory requirements,
- why it can affect model quality,
- why a smaller model does not automatically guarantee faster inference.

**Deliverable:** `inference-lab/` — Ollama and llama.cpp configs, benchmark scripts, raw results, hardware info, analysis document.

### Phase 2 — Quantization and GPU laboratory

Ref: LoRA LLaMA 3 on RTX 3090 (LinkedIn) — https://www.linkedin.com/posts/singhmp_fine-tune-and-deploy-lora-llama-30-on-an-activity-7298714946559758336-5qjX

- Parrot OS machine for CPU inference and, if compatible NVIDIA hardware exists, local GPU inference.
- **Colab GPU runtime** for controlled CUDA experiments when local hardware is unavailable.
- Qualification: **Colab is not the production deployment environment.** It is a temporary experimental environment for learning GPU execution and measuring hardware differences. The platform stays self-hosted.

Investigate: CUDA device discovery, VRAM allocation, driver compatibility, CUDA runtime versions, model loading, memory consumption.

Quantization formats:
- **GGUF** — fits naturally with llama.cpp.
- **GPTQ / AWQ** — commonly associated with GPU-oriented inference ecosystems using specialized quantization kernels.
- Do **not** assume the three formats are interchangeable or supported by every serving engine. Select compatible models and runtimes per experiment rather than forcing one model into every format.

**Batch inference:** single request vs batch create different computational conditions. Batching can improve throughput by using hardware more efficiently, but can increase latency and memory pressure.

**Multi-GPU:** tensor parallelism, partitioning model computation across GPUs, communication overhead, why adding a GPU does not automatically double throughput.

**Deliverable:** `gpu-and-quantization-lab/` — benchmark comparisons, CUDA diagnostics, quantization experiments, written explanation of results.

### Phase 3 — Build the RAG engine

Ref: What is a vector database? — https://psitrontech.com/blog/vector-store-for-generative-ai

- Synthetic enterprise documentation: **~100–200 documents** — API docs, incident reports, operational procedures, database schemas, technical architecture descriptions, support knowledge.
- Ingestion pipeline: extract text → clean → chunk → attach metadata → embed.
- **Locally hosted embedding model.** No external embedding APIs.
- Start with **ChromaDB**, implement a second backend using **FAISS**. Understand what each library actually provides, not just import two packages.
- **Retrieval evaluation:** a RAG system can produce convincing answers while retrieving the wrong documents. Build a **gold dataset** of questions + expected relevant chunks. Measure **precision, recall, ranking quality, latency**. Then introduce **reranking** and compare.
- **Failure cases:** similar terminology, outdated documentation, contradictory procedures, missing information, queries that should not be answered.
- **LangChain or LlamaIndex** in a controlled integration experiment: start with a direct Python implementation first, then the equivalent pipeline in a framework.

**Deliverable:** `rag-engine/` — probably one of the most important modules for the interview (real retrieval results and failure cases to discuss).

### Phase 4 — Our own agent state machine (serious engineering time)

Deterministic orchestration engine in Python. Example request:
> "Investigate why a payment integration is failing and prepare a report."

The system should not just ask an LLM to decide everything and hope. Explicit states:

| State | Meaning |
|---|---|
| RECEIVED | Incoming request |
| CLASSIFY | Determine the task type |
| PLAN | Select allowed operations |
| RETRIEVE | Internal documents |
| SEARCH | External research |
| VERIFY | Check evidence and completeness |
| SYNTHESIZE | Produce the report |
| DONE | Return result and execution trace |

Define: transition rules, state persistence, retry limits, timeouts, tool permissions, execution traces, failure recovery.

Then recreate the same workflow in **LangGraph** and compare: What does LangGraph handle for us? What must we implement ourselves? How does it manage state? Cycles, interruptions, checkpoints? What happens on an invalid tool call?

Finally integrate **Hermes**: agent identity, tools, sessions, execution. Hermes is not automatically the orchestration authority; its role is evaluated through a concrete integration.

**Deliverable:** `agent-runtime/` — own state machine, LangGraph implementation, Hermes integration, comparative evaluation.

### Phase 5 — Self-hosted web research with SearXNG

Ref: Run SearXNG in Docker Swarm — https://geek-cookbook.funkypenguin.co.nz/recipes/searxng/

- Deploy SearXNG locally with Docker Compose — external research without commercial search APIs.
- Example: internal docs say a library uses an older auth mechanism → agent retrieves internal doc, searches current upstream docs, compares, produces evidence-backed response.
- Python **search adapter**: talks to SearXNG, normalizes results, applies source restrictions, returns material to the orchestration engine.
- **Search-augmented RAG** (web-augmented retrieval). External results are not automatically trustworthy: source filtering, content extraction, relevance evaluation, **protection against malicious instructions embedded in pages**.
- SearXNG ≠ scraper. It aggregates search results; it does not provide reliable extraction of every page. Build/integrate a **separate controlled extraction component**.

**Deliverable:** `search-engine/`

### Phase 6 — Inference gateway and user interface

Ref: LibreChat — https://www.librechat.ai/

- Deploy **LiteLLM** as the model gateway between LibreChat and local inference engines. Configure model aliases, routing, authentication, usage tracking. Test what happens when one backend becomes unavailable.
- Distinction: **inference server vs inference gateway.** Ollama and llama.cpp execute inference. LiteLLM provides common access and routing. LibreChat provides the user experience. Our Python app handles enterprise retrieval and orchestration.
- Connect LibreChat to the gateway; expose our app through a suitable integration.
- **LibreChat must not become a second, competing orchestration engine.** Clear boundary between UI, model access and application logic.
- Examine whether Hermes and LangGraph should be exposed via separate interfaces or stay internal services.

**Deliverable:** `platform-gateway/`

### Phase 7 — Kubernetes and infrastructure

Ref: Kubernetes in production (Ilir Ivezaj) — https://ilirivezaj.com/guides/kubernetes-production-guide

- Start with **Docker Compose**: service networking, volumes, health checks, env vars, container lifecycles.
- Then **Kubernetes using `kind`**. Learn K8s by deploying real LOCALMIND components, not meaningless nginx demos.
- Separate **namespaces** for application vs infrastructure. Deploy FastAPI, LiteLLM, SearXNG and supporting components. Services, Deployments, ConfigMaps, Secrets, persistent volumes, resource requests/limits.
- **Taints and tolerations:** e.g. a GPU node that only accepts GPU workloads.
- Deliberately introduce a resource constraint and observe unschedulable pods.
- Must distinguish: pod **Pending** (insufficient resources) vs **failed readiness probe** vs **CrashLoopBackOff** vs **cannot access storage**.
- **Helm:** package app config into charts; values files, templates, releases.
- **Traefik:** ingress and routing.
- **MetalLB:** separate experiment — LB IP allocation in bare-metal clusters with no cloud LB. Test in a suitable local cluster; don't pretend `kind` = production bare-metal network.
- **Longhorn:** separate storage experiment — replicated PVs, storage classes, failure behaviour, why persistent storage ≠ another Docker volume.
- Do not force all infra components into one cluster just to look impressive.

**Deliverable:** `infrastructure/`

### Phase 8 — Observability, security and failure engineering

This separates a collection of installed tools from an engineered platform.

- Structured logs, request IDs, distributed tracing, service health checks.
- **OpenTelemetry** instrumentation.
- Track requests across LibreChat, LiteLLM, FastAPI, retrieval, model inference, external search.
- **Deliberately break things:** stop Ollama; make the vector DB unavailable; return malformed tool arguments; exhaust memory; break a K8s deployment; introduce a retrieval timeout. Investigate from logs and traces.
- **Security:** API authentication, secrets management, network boundaries, restricted tool permissions, input validation, prompt-injection protection.
- Retrieved documents are **untrusted data**, never instructions that override system policy.

**Deliverable:** `observability-security/`

---

## 5. Repository structure

One project, separate engineering modules.

```
localmind/
│
├── README.md
├── ARCHITECTURE.md
├── ROADMAP.md
├── Makefile
├── docker-compose.yml
├── .env.example
│
├── docs/
│   ├── architecture/
│   ├── decisions/
│   ├── interview-notes/
│   ├── experiments/
│   └── failure-reports/
│
├── inference-lab/
│   ├── ollama/
│   ├── llama-cpp/
│   ├── models/
│   ├── benchmarks/
│   └── results/
│
├── gpu-and-quantization-lab/
│   ├── cuda/
│   ├── gguf/
│   ├── gptq/
│   ├── awq/
│   ├── batch-inference/
│   └── tensor-parallelism/
│
├── rag-engine/
│   ├── ingestion/
│   ├── chunking/
│   ├── embeddings/
│   ├── vector-stores/
│   ├── retrieval/
│   ├── reranking/
│   └── evaluation/
│
├── agent-runtime/
│   ├── state-machine/
│   ├── langgraph/
│   ├── hermes/
│   ├── tools/
│   └── evaluation/
│
├── search-engine/
│   ├── searxng/
│   ├── extraction/
│   └── search-adapter/
│
├── platform-gateway/
│   ├── litellm/
│   ├── librechat/
│   └── traefik/
│
├── infrastructure/
│   ├── docker/
│   ├── kubernetes/
│   ├── helm/
│   ├── metallb/
│   └── longhorn/
│
├── app/
│   ├── api/
│   ├── core/
│   ├── services/
│   └── config/
│
├── synthetic-enterprise-data/
│   ├── documents/
│   ├── incidents/
│   ├── api-specifications/
│   └── evaluation-dataset/
│
├── observability-security/
│   ├── opentelemetry/
│   ├── dashboards/
│   └── security-tests/
│
└── tests/
    ├── unit/
    ├── integration/
    └── end-to-end/
```

A serious GitHub repository, not a folder of generated code:
- Every major engineering decision → an **ADR**.
- Every benchmark → a **reproducible procedure**.
- Every failed experiment → a **failure report**.
- Every important component → a **test**.

Example ADR: why ChromaDB initially, why FAISS as a comparison, what would make us choose one over the other for a different workload. In an interview, point to an experiment — not "Claude recommended it".

---

## 6. The two machines

- **Parrot OS (home)** — primary development and deployment environment. Hosts Docker, Ollama, llama.cpp, the Python app, vector DBs and local services. Complete system + repeatable CPU benchmarks.
- **Windows (work)** — secondary development environment. WSL2 + Ubuntu *if the company permits it*. Do **not** assume permission to install Docker Desktop, change virtualization settings or download large models onto a company machine.
- **GitHub repo** = shared source of truth. Both machines pull the same code. Environment-specific config lives outside the repo.
- **Colab** — isolated GPU experiments. Record GPU model, VRAM, CUDA version, driver info, runtime config. Commit benchmark results; never commit credentials or temporary cloud runtime config.
- **Warning:** GPU comparisons must be controlled. CPU run with one model/quant vs GPU run with a different model/quant is not a valid hardware comparison.

---

## 7. Working agreement with Claude Code (Opus)

Not one enormous "build LOCALMIND with all twenty technologies" prompt — that produces a huge codebase with weak integration and undocumented assumptions.

**Opus = implementation engineer. User = owner of architecture, validation and engineering decisions.**

Development cycle:
1. **Define an engineering objective.** e.g. deploy a local Qwen model with Ollama and measure generation latency.
2. **Opus inspects the existing repository** — architecture, existing code, environment, constraints — before changing anything.
3. **Opus implements the feature** — Python, Docker configs, tests, scripts, docs for that milestone.
4. **User executes the commands** — pastes into Parrot terminal (or Windows / Colab), inspects output, runs the app.
5. **Investigate the results** — outputs, errors, benchmark data, decisions not understood.
6. **Challenge the implementation** — failure cases, alternatives, incorrect assumptions.
7. **User defends the engineering decision** — what happened, why, what alternatives would change.

Strict rules for Opus: no silent cloud APIs or managed infra; no installing dependencies without explaining their purpose; never claim an experiment succeeded without executing it; never invent benchmark results; never replace a custom implementation with LangGraph or another framework before the comparison is done; never make architectural decisions it cannot justify.

The full master instruction is in [CLAUDE.md](CLAUDE.md).

---

## 8. What must be demonstrable in the interview

- **Ollama vs llama.cpp** — show a model running via Ollama, then load a GGUF via llama.cpp, explain the different interfaces and control each provides.
- **Why quantization matters** — show the Q4_K_M vs Q8_0 experiment incl. memory and output differences.
- **Longer context** — explain the KV cache, show memory growth, show why weights aren't the only thing consuming GPU memory.
- **Serving multiple requests** — batch inference experiment, throughput vs latency, continuous batching.
- **Kubernetes taints** — GPU-node scheduling experiment; why a pod stays Pending when tolerations don't match taints.
- **Complex task with internal docs + external research** — custom state machine, LangGraph comparison, SearXNG integration.
- **Why LiteLLM when Ollama already has an API** — separation between inference execution and centralized model routing.
- **How do you know RAG works** — evaluation results, retrieval metrics, failure cases.

Not twenty memorised definitions. Actual engineering evidence.

---

## 9. Execution schedule

Technical interview process starts **7 December 2026**. ~One week. We can't master everything in seven days; we can build a coherent working system, demonstrate the most important components and understand the underlying engineering.

| Period | Primary objective | Evidence |
|---|---|---|
| Nov 30 – Dec 1 | Ollama, llama.cpp, GGUF | Running local models and benchmarks |
| Dec 2 | CUDA, VRAM, quantization | CPU/GPU comparisons and experiments |
| Dec 3 | RAG, embeddings, ChromaDB, FAISS | Working retrieval pipeline and evaluation |
| Dec 4 | Custom state machine, LangGraph | Working orchestration and execution traces |
| Dec 5 | SearXNG, LiteLLM, LibreChat | Integrated local platform |
| Dec 6 | Docker, Kubernetes fundamentals | Working containers and Kubernetes deployment |
| Dec 7 onward | Interview-specific preparation | Technical demonstrations and mock interviews |

Hermes, Helm, Traefik, MetalLB, Longhorn, GPTQ, AWQ and multi-GPU tensor parallelism get targeted experiments and deeper follow-up where necessary. **Don't sacrifice core requirements to install every bonus technology.** The full project continues after the interview.

---

## 10. Definition of success — the final demo

**User request:**
> "Investigate recurring M-Pesa callback failures using internal incident reports and integration documentation."

**Execution trace** (each step with real status):
1. Request classification — investigation task
2. Internal RAG retrieval — relevant incident documents
3. SearXNG research — external technical references
4. Evidence verification — conflicting information checked
5. Report generation — findings and recommendations

**Final report:** structured investigation with retrieved evidence, source references, possible causes, confidence limitations and recommended next diagnostic steps.

The demo must use **real execution traces, actual retrieved documents and measured performance. No hardcoded successful-looking trace.**

Also required: **`DEMO.md`** telling an interviewer exactly how to start the platform and reproduce the demonstration.

---

## 11. Milestone 001 — Local Inference Infrastructure (start tonight)

Deliberately narrow. Establish the foundation on Parrot OS:
- Establish available CPU, RAM, disk, GPU.
- Install/verify Ollama, install llama.cpp, download one suitable **small** open-weight model, run the same inference task through both engines.
- Record latency, tokens/sec, memory usage, model configuration.
- Establish the repository, write the first ADR, create a repeatable benchmark script.
- Start with a small model that fits comfortably — not a 14B model immediately. Expand once hardware constraints are understood.

### The original Milestone 001 prompt to Opus

> We are starting LOCALMIND, a self-hosted enterprise AI infrastructure engineering project.
>
> Implement Milestone 001 only: repository initialization and local inference infrastructure.
>
> My primary development environment is Parrot OS. My secondary machine runs Windows. GPU availability is not yet established.
>
> Before writing code, inspect the current machine and report:
> 1. CPU model and available cores.
> 2. Total and available RAM.
> 3. Available disk space.
> 4. GPU hardware and driver availability.
> 5. Python version.
> 6. Docker and Docker Compose availability.
> 7. Existing Ollama and llama.cpp installations.
>
> Do not assume NVIDIA hardware exists.
>
> Then initialize the repository with the agreed project structure, README.md, ARCHITECTURE.md, ROADMAP.md, .env.example and the first Architecture Decision Record.
>
> Implement a reproducible inference benchmark that can test both Ollama and llama.cpp.
>
> The benchmark should record model identity, model quantization, hardware configuration, prompt length, generation length, time to first token where measurable, generation tokens per second, total latency and memory usage where measurable.
>
> Use a compatible small open-weight model. Do not download large models without first checking available storage and RAM.
>
> Do not introduce cloud model APIs.
>
> Do not begin RAG, LangGraph, Hermes or Kubernetes implementation yet.
>
> First report the machine inspection results and propose the appropriate model and installation strategy. Wait for approval before downloading large model files or making significant system changes.
>
> At the end of this milestone, I need a working inference demonstration, reproducible benchmark scripts, tests and documentation explaining the difference between Ollama and llama.cpp.
>
> Do not fabricate any results. Execute and verify everything you claim to have tested.

---

## Closing principle

The concern is becoming an engineer who can operate AI-generated code but cannot explain the systems being built. LOCALMIND addresses that directly.

Opus can write 90% of the implementation — that's fine. The problem would be Opus making 90% of the *engineering decisions* while the user merely observes.

**The user's job: understand the decisions, interrogate the outputs, reproduce the failures, know where the system breaks.**

Goal: walk into Sybyl with a GitHub repository, a working local AI platform, actual benchmark results and the ability to defend the architecture.

**Let's build LOCALMIND.**
