# Experiment 001 — Ollama vs llama.cpp, Q4_K_M vs Q8_0

- **Phase / milestone:** 1 / 001 — Local Inference Infrastructure
- **Run:** [`inference-lab/results/20261201-023443-parrot-home/`](../../inference-lab/results/20261201-023443-parrot-home/) (2026-12-01, 02:34–02:52 UTC, completed)
- **Decision record:** [ADR-0001](../decisions/0001-phase1-inference-engines-and-model.md)
- **Study notes:** [phase1-notes.md](../interview-notes/phase1-notes.md)

> Everything under **Measured** comes from the run files. Everything under **Explanation** or marked *hypothesis* is reasoning, not measurement.

---

## 1. The question

1. Does the **engine** matter? Same model file through Ollama and through llama.cpp.
2. What does **quantization** cost and buy? Same model at Q4_K_M and Q8_0.
3. How does **prompt length** change the waiting time?

## 2. Setup (one variable at a time)

| Fixed | Value |
|---|---|
| Machine | Parrot OS 6.3, i7-1185G7 (4 cores / 8 threads, AVX2 + AVX-512), 15.3 GiB RAM, no swap, no GPU |
| Power | AC plugged in at start and end (governor `powersave`) |
| Model | Qwen2.5-3B-Instruct, 3.1B parameters |
| Files | Q4_K_M blob `sha256-5ee4f07c…` · Q8_0 blob `sha256-4420ccb0…` — **the same files for both engines** |
| Engines | Ollama 0.40.16 (bundled runner) · llama.cpp b12864 (`2924a0e26`) |
| Settings | ctx 4096 · 4 threads · batch 512 / ubatch 512 · 1 slot · temperature 0 · seed 42 · max 128 new tokens |
| Prompts | `short` (~67 tokens) · `long` (~506 tokens, synthetic incident report) |
| Repeats | 1 warm-up (discarded) + 5 measured → **median** |
| Prefix cache | defeated with a random ID at the start of each prompt; max cached tokens 4–6 |
| Isolation | only one engine holds a model in RAM at a time |

## 3. Measured results

| engine | quant | prompt | TTFT ms | prefill tok/s | decode tok/s | anon MiB | file MiB |
|---|---|---|---|---|---|---|---|
| ollama | Q4_K_M | short (67) | 1001 | 63.3 | 10.93 | 2066 | 16 |
| llamacpp | Q4_K_M | short (66) | 964 | 64.6 | 10.83 | 1517 | 1853 |
| ollama | Q4_K_M | long (506) | 7352 | 68.6 | 10.39 | 2229 | 16 |
| llamacpp | Q4_K_M | long (507) | 7345 | 68.4 | 10.49 | 1673 | 1853 |
| ollama | Q8_0 | short (68) | 1612 | 39.0 | 6.63 | 3356 | 15 |
| llamacpp | Q8_0 | short (66) | 1609 | 39.1 | 6.62 | 249 | 3146 |
| ollama | Q8_0 | long (507) | 12905 | 39.1 | 6.44 | 3515 | 15 |
| llamacpp | Q8_0 | long (506) | 12654 | 39.7 | 6.47 | 401 | 3146 |

Other measured facts:
- llama-server start-up (until `/health` = ok): Q4 1.6 s, Q8 1.8 s.
- 37 of 40 measured requests hit the 128-token cap (`length`), 3 ended naturally (`stop`).
- Run-to-run spread mostly under 2%.
- On battery (earlier test, same day) decode dropped from ~11 to ~7.4 tok/s on both engines.

## 4. Findings

### F1 — The engines are equal in speed (within ~1–4%)
**Measured:** decode 10.93 vs 10.83 tok/s (Q4 short); every pair is this close.
**Explanation:** Ollama runs its own bundled copy of llama.cpp (`llama-server` fork). The maths kernels are the same; the difference is packaging, defaults and memory handling — not speed.

### F2 — Q8 is 1.65× slower, and the file is 1.70× bigger
**Measured:** decode Q4 10.9 → Q8 6.6 tok/s = 1.65×. File 1.80 GiB → 3.06 GiB = 1.70×.
**Explanation:** each new token needs the whole model read from RAM once. Decode speed ≈ memory bandwidth ÷ model size. The two ratios match, so **decode is memory-bound** on this machine.

### F3 — Waiting time grows with prompt length
**Measured:** TTFT 1.0 s (67 tokens) → 7.35 s (506 tokens) at Q4. Prefill speed stays ~64–69 tok/s.
**Explanation:** TTFT ≈ prompt tokens ÷ prefill speed → 506 ÷ 68.6 = 7.4 s ✅. Users wait longer for long prompts (e.g. RAG with many documents).

### F4 — Decode gets slightly slower with a long prompt
**Measured:** Q4 Ollama 10.93 → 10.39 tok/s (−5%).
**Explanation:** each new token attends to every earlier token; with more tokens in the KV cache there is more to read. Small at 500 tokens, large at 30k.

### F5 — Same speed, different memory picture
**Measured:** Ollama keeps ~2.0 GiB **anonymous** memory (its runner loads the weights into its own memory, no mmap). llama.cpp keeps the GGUF **file-mapped** (~1.8 GiB file-backed) and, for Q4_K only, makes a ~1.2 GiB repacked copy for AVX-512 (anon 1.5 GiB). For Q8_0 there is no repack: anon only 249 MiB.
**Why it matters:** file-backed pages can be dropped and re-read by Linux; anonymous pages cannot (no swap → OOM kill). Same speed, different behaviour under memory pressure.

### F6 — Memory estimate matches
**Estimate:** weights 1.8 GiB + KV cache (36 layers × 2 KV heads × 128 dims × 2 (K,V) × 2 bytes × 4096 tokens ≈ 144 MiB) + compute buffers (~100–250 MiB) ≈ 2.1–2.2 GiB.
**Measured (Ollama Q4):** 2066–2229 MiB anon ✅.

### F7 — Quality: first look only
Both Q4 and Q8 named the correct root cause (ingress buffer reduced from 16 KB to 8 KB) in the long incident prompt. **One prompt is not a quality evaluation** — a proper comparison needs a scored question set (planned for Phase 2/3).

### Open (hypotheses only, not proven)
- Prefill is also ~1.64× slower at Q8. Prefill is usually compute-bound, so this was not expected. *Hypothesis:* on this CPU the Q8 kernels are not faster per byte, or Q4_K benefits from the AVX-512 repack while Q8_0 does not.
- Anon memory grows ~160 MiB with the long prompt. *Hypothesis:* KV/compute buffers are allocated lazily as pages are first touched.

## 5. Trade-offs

1. **Q4 vs Q8:** Q4 is 1.7× smaller and ~1.65× faster on this CPU, at some quality cost. Q8 is closer to the original model but needs more RAM and is slower. On a RAM-limited laptop, Q4 is the right default; with spare memory and quality-sensitive tasks, Q8.
2. **Ollama vs llama.cpp:** Ollama is easier (model registry, one command, auto load/unload), but hides flags and loads the whole model into its own memory. llama.cpp gives full control (every flag, mmap, logs) but you manage files and processes yourself. Same speed — choose on control vs convenience.
3. **Context size vs memory:** a larger context lets the model see more text (more RAG documents), but the KV cache grows linearly (~36 KB per token here: 144 MiB at 4k, ~1.1 GiB at 32k) and TTFT grows with prompt length.
4. **Median of 5 runs vs speed of testing:** more runs give more reliable numbers but the full matrix already took 17 minutes.

## 6. Failure scenarios seen or expected

| Scenario | What happens | Seen? |
|---|---|---|
| Laptop on battery | ~35% slower decode; results not comparable | ✅ seen |
| Both engines holding a model | they fight for memory bandwidth → both slower | prevented by design |
| Prefix cache reused | prefill looks impossibly fast | prevented (nonce); checked via `max_cached_tokens` |
| Port 8080 already used | benchmark stops with a clear error | handled in code |
| Model too big for free RAM (no swap) | process killed by the OOM killer | not seen; ADR-0001 chose 3B for this reason |
| Ollama not running / model not pulled | clear `EngineError` | handled in code |

## 7. Reproduce

```bash
cd inference-lab/benchmarks
python3 -m localbench --help
python3 -m localbench                                   # full matrix (~17 min on the Parrot laptop)
python3 -m localbench --engines ollama --quants Q4_K_M --prompts short --runs 2   # quick check
```
Plug in the charger first. Results land in `inference-lab/results/<timestamp>-<machine>/`.

Unit tests (no engines needed): see [inference-lab/benchmarks/README.md](../../inference-lab/benchmarks/README.md).

## 8. Known limitations

- One CPU-only laptop; numbers do not transfer to servers or GPUs (Phase 2).
- One model family (Qwen2.5-3B) at two quant levels.
- Quality is not scored yet (F7).
- Concurrency = 1 and no batching (Phase 2).
- Memory columns are Linux-only (`/proc`); blank on Windows.
- Ollama's bundled runner is a different llama.cpp version from upstream b12864; "engine" differences include version differences.

## 9. Interview questions

**Q: What's the difference between Ollama and llama.cpp?**
A: llama.cpp is the inference engine — it loads a GGUF file and runs the maths. Ollama is a manager around a bundled llama.cpp: model registry, downloads, simple API, automatic load/unload. In my benchmark on the same GGUF file they were within 1–4% in speed; the differences were in memory handling and how much control you get.

**Q: Why is generating tokens slower than reading the prompt?**
A: Prefill processes all prompt tokens together, reading the weights once for many tokens. Decode is autoregressive — one token at a time, and each token needs a full read of the weights from memory. I measured ~64 tok/s prefill vs ~11 tok/s decode.

**Q: How do you know decode is memory-bound?**
A: Q8 is 1.70× bigger than Q4 and decode was 1.65× slower. If it were compute-bound, the ratio wouldn't follow file size so closely.

**Q: What does quantization do?**
A: It stores each weight with fewer bits. Q4_K_M uses ~4.5–5 bits on average, Q8_0 ~8.5. Fewer bits → smaller file → less memory to read per token → faster decode and less RAM, at some quality cost.

**Q: What is GGUF?**
A: A single binary file format for llama.cpp containing the (already quantized) weights plus metadata: architecture config, tokenizer and chat template. Hugging Face models usually come as safetensors plus separate config/tokenizer files and are converted to GGUF.

**Q: What uses memory besides the weights?**
A: The KV cache (grows with context: ~36 KB per token for this model, 144 MiB at 4k tokens, ~1.1 GiB at 32k) and compute buffers. My estimate of 2.1–2.2 GiB matched the measured 2.07–2.23 GiB.

**Q: What's TTFT and what drives it?**
A: Time to first token — how long the user waits before anything appears. It's roughly prompt tokens ÷ prefill speed: 506 tokens ÷ 68.6 tok/s ≈ 7.4 s, and I measured 7.35 s.

**Q: How did you make the benchmark fair?**
A: Same GGUF file for both engines, same settings copied from Ollama's runner, only one engine in RAM at a time, warm-up discarded, median of 5, prefix cache defeated with a random ID, power state recorded — I found that battery mode made decode ~35% slower.
