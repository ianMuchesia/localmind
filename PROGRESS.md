# LOCALMIND — Progress Tracker

> **Resume protocol:** new chat, any machine → `git pull` → tell Claude "continue". Claude reads this file + PLAN.md + CLAUDE.md and picks up at **Next step**.
> Claude updates this file at the end of every block.

**Interview:** technical process starts **7 Dec 2026**. Schedule in [PLAN.md §9](PLAN.md#9-execution-schedule).

---

## Current position

- **Phase:** 1 — Local inference laboratory
- **Milestone:** 001 — Local Inference Infrastructure
- **Repo:** https://github.com/ianMuchesia/localmind (public)
- **Block:** 1.5 — benchmark code written (user pasted every file, each tested by hand); unit tests still to write
- **Machine now:** leaving Parrot (home) → going to Windows (work)
- **Next step (at work, Windows):** write pytest unit tests for `localbench` (pure functions — no engines needed) → `inference-lab/benchmarks/README.md` (how to run). Then at home: full measured run **plugged in** (1.6) → analysis doc (1.7).
- **Open question:** first benchmark request showed prefill 58 tok/s vs 92 tok/s by hand — single run, cause unknown; check in the full run.
- **Found 2026-12-01:** on BATTERY decode fell ~11 → ~7.4 tok/s on both engines (governor `powersave`). Benchmark now records power state; only compare plugged-in runs.
- **Gotcha:** GitHub "latest" llama.cpp release (v1.1.0) has no binaries — pick the newest `bNNNN` release with `llama-*-bin-win-cpu-x64.zip` (Linux: `ubuntu-x64`)

## Status board

| # | Block | Status | Machine | Notes |
|---|---|---|---|---|
| 0 | Plan captured (PLAN.md, CLAUDE.md, PROGRESS.md) | ✅ done | Windows | 2026-11-30 |
| 1.1 | Machine inspection — Windows work | ✅ done | Windows | see below |
| 1.1b | Machine inspection — Parrot OS home | ✅ done | Parrot | 2026-12-01, see below |
| 1.2 | Repo skeleton + README/ARCHITECTURE/ROADMAP/.env.example + ADR-0001 | ✅ done | Windows | 2026-11-30 |
| 1.3 | GitHub repo created + first push | ✅ done | Windows | `.gitattributes` forces LF for Linux |
| 1.4 | llama.cpp installed + Q8_0 model pulled | ✅ done (Windows + Parrot) | Windows | user approved both downloads |
| 1.5 | Benchmark script (Ollama + llama.cpp → JSON/CSV) + tests | 🟡 code done, tests todo | Parrot | `inference-lab/benchmarks/localbench/` — run: `cd inference-lab/benchmarks && python3 -m localbench --help` |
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

### Parrot OS home machine — inspected 2026-12-01
| Item | Value |
|---|---|
| OS | Parrot Security 6.3 (lorikeet), kernel 6.12.12-amd64 |
| CPU | Intel Core i7-1185G7 @ 3.00GHz — 4 cores / 8 threads (laptop) — **AVX2 + AVX-512** |
| RAM | 15 GiB total, ~8.0 GiB available at inspection · **no swap** (out-of-memory = process killed, not slowed) |
| Disk | 136 GB free on / (nvme) |
| GPU | Intel Iris Xe (integrated, TigerLake) — **no NVIDIA, no CUDA** |
| Python | 3.11.2 |
| Docker | 28.1.1 · Compose v2.35.1 |
| Ollama | **0.40.16** (Windows has 0.40.18 — record version with every result) |
| Models | `qwen2.5:3b` (Q4_K_M, 1.9 GB) ✅ · `qwen2.5:3b-instruct-q8_0` (Q8_0, 3.3 GB) ✅ pulled 2026-12-01 |
| llama.cpp | **b12864** (commit 2924a0e26) `llama-b12864-bin-ubuntu-x64.tar.gz` in `inference-lab/llama-cpp/bin/` (git-ignored), sha256 `adc3beb0…1db03`; ships per-CPU backends (`libggml-cpu-*.so`), best one picked at load |
| Blobs | Q4 `sha256-5ee4f07c…`, Q8 `sha256-4420ccb0…` — **same hashes as Windows** → byte-identical weights on both machines |
| git | yes · `gh`: no |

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

## How the benchmark works (localbench)
- `config.toml` = the experiment (shared); env vars = the machine (`.env.example`).
- Only one engine holds a model in RAM at a time (Ollama unloaded via `keep_alive: 0`; our llama-server started/stopped per model).
- Random ID at the start of the system message defeats the prefix cache; `max_cached_tokens` in the summary proves it (~3–5).
- llama-server flags copied from Ollama's own runner: `-c 4096 -np 1 -t 4 -b 512 -ub 512`.
- Warm-up excluded, median of N runs. JSON (everything incl. answers) + runs.csv + summary.csv. Server logs git-ignored (contain local paths).
- **Discovered:** Ollama 0.40.16 runs a bundled llama-server fork (`0.9.0-dev`, commit 6c01da627) with `--load-mode none` (no mmap → ~2.0 GB anonymous) vs upstream llama.cpp b12864 mmap + AVX-512 repack (~1.5 GB anon + ~1.8 GB file-backed).
- **Windows caveat:** memory/power columns come from Linux `/proc` + `/sys` → blank on Windows (code degrades, doesn't crash).

## Q&A the user has asked (interview material)
- **Study notes:** [docs/interview-notes/phase1-notes.md](docs/interview-notes/phase1-notes.md) — prefill/decode, KV cache, prefix cache, GGUF, KV maths + GQA, Linux memory (mmap/repack/anon vs file), machine specs.
- **Why download a second Qwen?** Same model, different precision. Have Q4_K_M (~4.5 bits/weight, 1.9 GB); need Q8_0 (~8.5 bits, ~3.3 GB) to measure what quantization costs/buys. Comparing two *different* models wouldn't isolate the quantization effect.

- **What is an ADR?** A short note recording one decision + why + what we rejected. So in the interview you can explain decisions instead of "Claude picked it".
- **Q4 vs Q8 sizes?** Q4 = 1.9 GB (~4 bits per number), Q8 = 3.3 GB (~8 bits per number). Same model, two "photo qualities".

## How the user likes explanations
Simple English. Short. One idea at a time. Stop and let them ask. Don't rush or be robotic: mentor tone, analogies, and let the user run commands themselves so they *see* results (not only Claude's runs).

## Open questions
- (none)

## Results log
_(measured results only — link to files in inference-lab/results/)_
