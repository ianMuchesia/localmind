# Phase 1 notes — how a local LLM actually runs

> My own study notes from Milestone 001 (1 Dec 2026).
> **Measured** = I ran it on my Parrot machine and saw the number. **Theory** = expected from how it works, not yet measured.
> The measured numbers here come from single runs, not the benchmark. They're useful to learn from but aren't benchmark results.

---

## 1. The machine (Parrot OS home laptop)

| Item | Value |
|---|---|
| CPU | Intel Core i7-1185G7 (11th gen, Tiger Lake), 4 cores / 8 threads |
| CPU instructions | AVX2 **and AVX-512** (incl. AVX512_VNNI) |
| RAM | 15 GiB total, ~8 GiB available · **no swap** |
| GPU | Intel Iris Xe (integrated) — no NVIDIA, no CUDA |
| Disk | 136 GB free |
| OS | Parrot Security 6.3, kernel 6.12 |
| Ollama | 0.40.16 |
| llama.cpp | b12864 (commit 2924a0e26), prebuilt `ubuntu-x64` |

**Compared to the Windows work laptop** (i7-8650U, 8th gen, AVX2 only, ~4 GB free RAM): the home machine is newer, has AVX-512 and twice the free RAM. I'd *expect* it to be faster, but **never mix results from the two machines**. Same core count doesn't mean same hardware.

**Why "no swap" matters:** when RAM runs out, a system with swap slows down (it spills to disk). Mine has none, so Linux **kills the process** instead (the OOM killer).

---

## 2. Model size and quantization

Model: **Qwen2.5-3B-Instruct**, **3.09 billion weights**. Released in **BF16** = 16 bits = 2 bytes per weight.

**Formula:** size ≈ number of weights × bytes per weight

| Version | Bytes/weight | Estimate | Real file | Why bigger |
|---|---|---|---|---|
| BF16 (original) | 2 | 6.2 GB | ~6.2 GB | — |
| Q8_0 | 1 | 3.1 GB | 3.3 GB | scale numbers |
| Q4_K_M | 0.5 | 1.55 GB | 1.9 GB | scales + some layers kept at 6 bits |

- **Q8_0 = 8.5 bits/weight:** weights are stored in blocks of 32, and each block has one 16-bit scale. 8 + 16/32 = 8.5.
- **Q4_K_M ≈ 5 bits/weight** (llama.cpp reports **4.99 BPW**). The "_M" = medium **mix**: 216 tensors are q4_K, **37 sensitive tensors are q6_K**, 181 small ones are f32.
- Quantization = writing each number with less precision (12.37 → 12). Same brain, rounded more.

---

## 3. GGUF — the file format

GGUF is a **binary** file. First bytes of my Q4 file (measured with `xxd`):

```
47 47 55 46 | 03 00 00 00 | 434 tensors | 35 metadata keys | general.architecture …
  "GGUF"       version 3
```

Four sections, in order:
1. **Header** — magic "GGUF", version, counts
2. **Metadata** — architecture, layer count, tokenizer vocabulary, **chat template**
3. **Tensor index** — name, shape, quant type, position of each tensor
4. **Tensor data** — the weights, aligned on fixed byte boundaries

Why it's designed this way:
- **One self-contained file.** The Hugging Face original is `.safetensors` + `config.json` + `tokenizer.json`. GGUF is one file, which is why llama.cpp can run Ollama's file directly.
- **Built for mmap.** Aligned data can be mapped straight into memory with no conversion.
- **Quant type per tensor**, so one file can mix q4_K / q6_K / f32.

**Ollama stores models by fingerprint.** File name = its sha256 hash (content-addressed storage, same idea as Docker images). My blobs on both machines:
- Q4: `sha256-5ee4f07c…` · Q8: `sha256-4420ccb0…` → **identical on Windows and Parrot**, byte for byte.

---

## 4. Ollama vs llama.cpp (the short version)

- Model file = recipe book. Engine = chef.
- **llama.cpp** = the chef: low-level engine doing the maths on the CPU. Shows everything (e.g. the `'</s>' was not control-type` warning, memory breakdown, CPU backend).
- **Ollama** = a restaurant built around a llama.cpp-derived engine: easy downloads, API, loads/unloads models for you. Convenience, less visibility.
- We give both the **same GGUF file**, so any difference is the engine, not the model.
- llama.cpp ships **14 CPU versions** of its maths library (`libggml-cpu-haswell.so`, `-icelake.so`, `-zen4.so`…) and picks the best at startup. **Measured:** mine loaded `libggml-cpu-icelake.so` (AVX-512).

---

## 5. Tokens and the chat template

I typed: `In one sentence, what is M-Pesa?` → the model received **39 tokens**.

The chat template wraps my message (measured via llama-server `/apply-template`):

```
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
In one sentence, what is M-Pesa?<|im_end|>
<|im_start|>assistant
```

| Tokens | What | Count |
|---|---|---|
| 1–21 | hidden system message | 21 |
| 22–24 | "user speaks" markers | 3 |
| 25–34 | **my actual question** | **10** |
| 35–39 | "assistant answers" markers | 5 |

Only 10 of 39 tokens were mine. "M-Pesa" became 3 tokens (`M`, `-P`, `esa`).

---

## 6. Prefill (reading) and decode (writing)

Every request has **two steps**:

```
request → PREFILL (read all prompt tokens at once) → first token appears → DECODE (write one token at a time) → done
```

**Measured** (Q4, llama.cpp, first request, single run):

| Step | Tokens | Time | Speed |
|---|---|---|---|
| Prefill | 39 | 0.42 s | ~92 tokens/s |
| Decode | 29 | 2.50 s | ~11 tokens/s |

- **Time to first token (TTFT)** ≈ prefill time ≈ 0.42 s.
- **Prefill is fast:** all tokens are known, so they're processed **together** and share one trip through the weights.
- **Decode is slow:** each token depends on the previous one, so it's **one at a time**, and every token needs **a full trip through all 1.9 GB of weights**.
- So decode mostly **waits for RAM**, which is called **memory-bandwidth-bound**. Rough check: 1.93 GB × 11.2 tok/s ≈ 21.6 GB/s pulled from RAM.

**Theory → prediction to test:** if decode is memory-bound, Q8 (3.3 GB, ~1.7× more data per token) should decode roughly 1.7× slower than Q4. *Not measured yet; the benchmark will check it.*

**Interview line:** "Quantization speeds up decode not because the maths is faster, but because there's less data to move from RAM per token."

---

## 7. KV cache: the notes

While reading the prompt, the model makes **notes** for every token: two lists of numbers called **K (key)** and **V (value)**. It keeps them in RAM. While writing, each new token looks back at those notes instead of re-reading the prompt.

> A student reading an exam question, writing notes in the margin, and using the notes while writing the answer.

The KV cache is used **inside one request**. It's the extra RAM that the file size doesn't include, and it **grows with the length of the conversation**.

---

## 8. Prefix cache (prompt caching): keeping the notes

**It's not a different thing. It's the KV cache, kept around for the next request.**

| | What | When |
|---|---|---|
| KV cache | the notes | inside one request |
| Prefix cache | *keeping* the notes | across requests |

If the next prompt **starts with the same tokens**, the server reuses the notes and only prefills the new part. It matches **token by token from the start** and stops at the **first difference**.

**Measured in my own terminal** (Q4, llama.cpp):

```
1st "what is Airtel Money?":  reused 30 | read 10 | prefill 201 ms
2nd same question:            reused 39 | read  1 | prefill  97 ms
```

- 30 reused because the server still had "…In one sentence, **what is** M-Pesa?". Same up to "what is".
- Always at least **1 token read**, because the model must run the last token to predict the next word.
- 1 token alone costs ~100 ms (vs ~11 ms/token in a big prefill): it can't share the trip through the weights.

Why it matters:
1. Chat resends the **whole history** each message, so caching saves re-reading it.
2. **Stable content first, changing content last.** A timestamp at the start breaks the cache for everything after.
3. It **costs RAM** (llama-server has 4 slots, each keeps notes).
4. Matters for RAG (Phase 3): where retrieved documents go in the prompt changes what can be cached.

⚠️ **For benchmarks:** the prefix cache makes repeated runs look faster. A fair benchmark must turn it off or account for it.

---

## 9. KV cache size: the calculation

From the model's metadata: **36 layers**, embedding 2048, **16 attention heads**, **2 KV heads**, so head size = 2048 ÷ 16 = 128.

```
per token = 2 (K and V) × 36 layers × 2 KV heads × 128 numbers × 2 bytes (f16)
          = 36,864 bytes ≈ 36 KB per token

at -c 4096:  36,864 × 4096 = 150,994,944 bytes = exactly 144 MiB
```

**Measured:** llama.cpp reported `context = 144 MiB`. The maths matches to the byte.

---

## 10. Grouped-Query Attention (GQA)

The model has **16 attention heads** but only **2 KV heads**. Groups of 8 heads **share** one set of notes.

| | KV at 4096 tokens | KV at 32,768 tokens (max) |
|---|---|---|
| **With GQA** (2 KV heads), Qwen | **144 MiB** | 1.15 GB |
| Without GQA (16 KV heads) | 1.15 GB | **9.2 GB** |

Without GQA, full 32k context would not fit in my laptop's RAM. That's why modern models use it. (The "without" column is theory, calculated, not measured.)

**Interview line:** "Weights are fixed at 1.8 GB for Qwen 3B Q4. The KV cache grows with context: about 36 KB per token, so 144 MB at 4k and 1.15 GB at 32k, and parallel requests multiply it. GQA keeps it 8× smaller than it would be otherwise."

---

## 11. How Linux gives the model memory

**Measured** (llama-server, Q4, `-c 4096`):

llama.cpp's own breakdown (MiB):
```
                model   context   compute
Host             569  +   144   +    88
CPU_REPACK      1265  +     0   +     0
```
→ weights 1834 + KV cache 144 + compute 88 ≈ **2066 MiB**

But Linux said the process uses **3324 MB**. Splitting it via `/proc/<pid>/smaps_rollup`:

```
File-backed (the GGUF file, mmapped):   1835 MiB
Anonymous (llama.cpp's own memory):     1471 MiB  = repacked copy + KV cache + compute
                                        ≈ 3.3 GB  ✅
```

**Why the weights are in RAM twice:**
- **mmap:** Linux maps the GGUF file into memory instead of llama.cpp reading it in. Pages are loaded from disk when touched.
- **Repack:** to run fast on AVX-512, llama.cpp **rearranges 1265 MiB of weights into a CPU-friendly layout**, which makes a copy in its own (anonymous) memory.

**Two kinds of memory:**

| Kind | What | Under memory pressure |
|---|---|---|
| **File-backed** | the mmapped GGUF | Linux can **drop it** and re-read from disk later |
| **Anonymous** | repacked copy, KV cache, compute | nowhere to go; with no swap → **OOM kill** |

So "how much RAM does it need?" really means: **must have ~1.5 GB**, **shows ~3.3 GB**, and ~1.8 GB of that Linux can take back.

---

## 12. Ollama is a manager around its own llama-server

**Measured** (Ollama 0.40.16, from `/proc/<pid>/cmdline` while a model was loaded): Ollama starts a **bundled llama-server** for each model:

```
/usr/local/lib/ollama/llama-server --model …sha256-5ee4f07c… -c 4096 -np 1 -t 4 -b 512 -ub 512 --load-mode none …
```

- It's a **fork** of llama.cpp (`0.9.0-dev`, commit 6c01da627), not the same build as my upstream llama.cpp (b12864).
- `--load-mode none` means **no mmap**: Ollama reads the whole model into its own memory.

| | Anonymous | File-backed |
|---|---|---|
| My llama-server (mmap + AVX-512 repack) | ~1.5 GB | ~1.8 GB |
| Ollama's llama-server (no mmap) | **~2.0 GB** | ~0.02 GB |

The same file is loaded two different ways. So "Ollama vs llama.cpp" really means **two builds of the same engine with different settings**, plus Ollama's model management on top.

---

## 13. How to run a fair benchmark

The rule: **change one thing at a time, and keep everything else the same.**

| Rule | Why | How localbench does it |
|---|---|---|
| **Same conditions for every run** | Anything that changes during the run gets mixed into the result | Power state, hardware and versions recorded with every result |
| **One engine in RAM at a time** | Decode is memory-bound, so two models compete for RAM bandwidth | Ollama unloaded (`keep_alive: 0`) before llama.cpp starts, and the reverse |
| **Same settings on both engines** | Otherwise you're measuring settings, not engines | llama-server flags copied from Ollama's own runner: `-c 4096 -np 1 -t 4 -b 512 -ub 512` |
| **Defeat the prefix cache** | Repeated prompts get faster and would cheat | Random ID at the very start of the system prompt. `max_cached_tokens` stays ~3–5, which proves it |
| **Warm-up run, thrown away** | First request pays for model load + cold memory | 1 warm-up per combination, kept in runs.csv but excluded from the summary |
| **Median of several runs, not one run** | One run can mislead (my first request: prefill 58 tok/s vs 92 by hand) | 5 runs, median reported |
| **Median, not average** | One outlier drags the average | 425, 428, 430, 431, **807** → average 504, median **430** |

### Why the charger must be plugged in

On battery, a laptop lowers the CPU's power limit to save charge. Worse, the speed **keeps changing** with battery level, temperature and background load.

**Measured** — same Q4 model, same code, decode speed on different runs today: **11.2, 11.1, 7.4, 9.3–10.3 tok/s**. That's about a 30% swing. The kernel showed the charger disconnected each time it was checked, so these were (probably all) on battery. Nobody recorded it at the time, which is why localbench now records it automatically.

The benchmark runs Q4 first and Q8 later. On battery:
```
Q4 runs  → battery 92%
Q8 runs  → battery 75%, throttling more
```
Then a slower Q8 could be **quantization** (what we want to measure) or **the battery draining** (noise), and you couldn't tell which.

How to check on Linux:
```bash
cat /sys/class/power_supply/AC/online      # 1 = plugged in
cat /sys/class/power_supply/BAT0/status    # Charging / Discharging
```

**Interview line:** "Before benchmarking I control the environment: power source, background load and thermal state, and I record it with the results. Laptops throttle on battery, and the throttling changes over time, so a long benchmark would measure the battery draining as well as the software. Production servers are never on battery anyway."

---

## 14. Things I can now explain

- [ ] Why Q4 is ~1.9 GB and Q8 ~3.3 GB (weights × bytes, plus scales)
- [ ] What GGUF is and why it suits mmap
- [ ] Prefill vs decode, and why decode is slower (memory-bound)
- [ ] KV cache vs prefix cache
- [ ] KV cache size from the model's shape, and what GQA saves
- [ ] Why the process uses more RAM than the file size (mmap + repack + KV + compute)
- [ ] File-backed vs anonymous memory, and why no swap means OOM kill
- [ ] What Ollama actually runs underneath (a bundled llama-server fork, no mmap)
- [ ] How to make a benchmark fair: one variable, same settings, no cache, warm-up, median
- [ ] Why the charger must be plugged in (throttling that changes over time)
