# LOCALMIND — Progress Tracker

> **Resume protocol:** new chat, any machine → `git pull` → tell Claude "continue". Claude reads this file + PLAN.md + CLAUDE.md and picks up at **Next step**.
> Claude updates this file at the end of every block.

**Interview:** technical process starts **7 Dec 2026**. Schedule in [PLAN.md §9](PLAN.md#9-execution-schedule).

---

## Current position

- **Phase:** 1 — Local inference laboratory
- **Milestone:** 001 — Local Inference Infrastructure
- **Repo:** https://github.com/ianMuchesia/localmind (public)
- **Block:** 1.4 — Windows: llama.cpp b12864 ✅, Q4 ✅, Q8_0 ✅ (all ready for benchmarking on Windows)
- **Where the user is going next:** HOME (Parrot OS) → follow "AT HOME" steps below
- **Next step:** set up Parrot (inspect → Ollama → `qwen2.5:3b` + `qwen2.5:3b-instruct-q8_0` → llama.cpp b12864 ubuntu-x64) → write benchmark script + tests → first measured run
- **Gotcha:** GitHub "latest" llama.cpp release (v1.1.0) has no binaries — pick the newest `bNNNN` release with `llama-*-bin-win-cpu-x64.zip` (Linux: `ubuntu-x64`)

## Status board

| # | Block | Status | Machine | Notes |
|---|---|---|---|---|
| 0 | Plan captured (PLAN.md, CLAUDE.md, PROGRESS.md) | ✅ done | Windows | 2026-11-30 |
| 1.1 | Machine inspection — Windows work | ✅ done | Windows | see below |
| 1.1b | Machine inspection — Parrot OS home | ⏳ todo | Parrot | run the script below at home |
| 1.2 | Repo skeleton + README/ARCHITECTURE/ROADMAP/.env.example + ADR-0001 | ✅ done | Windows | 2026-11-30 |
| 1.3 | GitHub repo created + first push | ✅ done | Windows | `.gitattributes` forces LF for Linux |
| 1.4 | llama.cpp installed + Q8_0 model pulled | ✅ done (Windows) / ⏳ Parrot | Windows | user approved both downloads |
| 1.5 | Benchmark script (Ollama + llama.cpp → JSON/CSV) + tests | ⏳ todo | | |
| 1.6 | First measured run + Q4_K_M vs Q8_0 | ⏳ todo | | |
| 1.7 | Analysis doc: Ollama vs llama.cpp + interview Q&A | ⏳ todo | | |

## Machine facts (measured, not assumed)

### Windows work machine — inspected 2026-11-30
| Item | Value |
|---|---|
| CPU | Intel Core i7-8650U @ 1.90GHz — 4 cores / 8 threads (laptop, AVX2) |
| RAM | 15.8 GB total, ~4.2 GB free at inspection time |
| Disk | C: 46.6 GB free · E: 47.6 GB free |
| GPU | Intel UHD 620 (integrated) — **no NVIDIA, no CUDA** |
| Python | 3.13.7 |
| Docker | Docker Desktop installed (Compose v2.34.0) — engine **stopped** at inspection |
| WSL | only `docker-desktop` distro (stopped) — no Ubuntu |
| Ollama | **0.40.18 installed**; models: `qwen2.5:3b` (1.9 GB), `nomic-embed-text` (274 MB) |
| llama.cpp | **b12864** prebuilt win-cpu-x64 in `inference-lab/llama-cpp/bin/` (git-ignored), sha256 `758FC7C4…61F0` |
| Q4 file | `qwen2.5:3b` → blob `sha256-5ee4f07c…`, **1.80 GiB** (Ollama shows "1.9 GB"), header `GGUF` → llama.cpp can load it directly |
| Q8 file | `qwen2.5:3b-instruct-q8_0` → blob `sha256-4420ccb0…`, **3.06 GiB** (Ollama shows "3.3 GB"), quantization Q8_0, 3.1B params |
| git | yes · `gh` CLI: no |

### 🏠 AT HOME — do these steps in order (Parrot OS)

**Step 1 — get the project**
```bash
cd ~ && git clone https://github.com/ianMuchesia/localmind.git && cd localmind
```

**Step 2 — check the machine** (run the inspection script below, copy the output)

**Step 3 — open Claude Code inside `~/localmind` and say "continue"**, then paste the output from Step 2.
Claude will look at your RAM/GPU and then guide the installs (Ollama, the two Qwen models, llama.cpp).
Do not install anything big before Claude has seen the machine facts.

Inspection script:
```bash
echo "--- CPU"; lscpu | grep -E 'Model name|^CPU\(s\)|Thread|Flags' | cut -c1-200
echo "--- RAM"; free -h
echo "--- DISK"; df -h / $HOME
echo "--- GPU"; lspci | grep -iE 'vga|3d|nvidia'; nvidia-smi 2>/dev/null || echo "no nvidia-smi"
echo "--- TOOLS"; python3 --version; docker --version; docker compose version; ollama --version; ollama list; which llama-cli llama-server git gh
```

## Decisions log
- [ADR-0001](docs/decisions/0001-phase1-inference-engines-and-model.md) — Ollama + llama.cpp on **byte-identical** GGUF (llama.cpp loads Ollama's blob files); Qwen2.5-3B-Instruct; Q4_K_M vs Q8_0.

## Q&A the user has asked (interview material)
- **Why download a second Qwen?** Same model, different precision. Have Q4_K_M (~4.5 bits/weight, 1.9 GB); need Q8_0 (~8.5 bits, ~3.3 GB) to measure what quantization costs/buys. Comparing two *different* models wouldn't isolate the quantization effect.

- **What is an ADR?** A short note recording one decision + why + what we rejected. So in the interview you can explain decisions instead of "Claude picked it".
- **Q4 vs Q8 sizes?** Q4 = 1.9 GB (~4 bits per number), Q8 = 3.3 GB (~8 bits per number). Same model, two "photo qualities".

## How the user likes explanations
Simple English. Short. One idea at a time. Stop and let them ask.

## Open questions
- (none)

## Results log
_(measured results only — link to files in inference-lab/results/)_
