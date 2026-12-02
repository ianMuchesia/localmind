# Experiment 005 — GPTQ vs AWQ vs FP16 on vLLM (Kaggle T4)

- **Phase / block:** 2 / 2.5
- **Run:** [`gpu-and-quantization-lab/vllm-quant/results/20261202-132158-kaggle-t4-vllm/`](../../gpu-and-quantization-lab/vllm-quant/results/20261202-132158-kaggle-t4-vllm/) (includes `gpu_log_2.5.csv`, one row per second; vLLM logs kept locally, git-ignored; key lines quoted below)
- **Script:** [vllmbench.py](../../gpu-and-quantization-lab/vllm-quant/vllmbench.py) · **Cells:** [kaggle-cells-2.5.md](../../gpu-and-quantization-lab/vllm-quant/kaggle-cells-2.5.md)

> **Measured** = run files, vLLM's log, nvidia-smi log. **Explanation / hypothesis** = reasoning, marked as such.

## 1. The question

GGUF is a file format; **GPTQ** and **AWQ** are 4-bit quantization *methods* that use calibration data (GPTQ compensates rounding error; AWQ protects weights tied to large activations). They are served by GPU engines such as vLLM, not llama.cpp.

On one engine (vLLM), so only the weight format changes: how do GPTQ-Int4, AWQ and the unquantized FP16 model compare in speed, memory and batching?

## 2. Setup

| | |
|---|---|
| Hardware | Kaggle Tesla T4 (GPU 0 only), driver 580.178.04, 70 W power limit, max SM clock 1590 MHz; 4 vCPU Xeon 2.0 GHz, 31 GiB RAM |
| Engine | **vLLM 0.34.0** (V1 engine), torch 2.14.0+cu130 |
| Models (Hugging Face, official Qwen) | `Qwen2.5-3B-Instruct` rev `aa8e7253`, `-GPTQ-Int4` rev `68c42760`, `-AWQ` rev `3559b226` |
| vLLM settings | `--dtype float16` (T4 has no BF16), `--max-model-len 4096`, `--gpu-memory-utilization 0.9`, `--seed 42`, `--no-enable-prefix-caching`; CUDA graphs on (default) |
| Requests | same system prompt, prompts, nonce trick, temp 0, 128 max tokens as localbench; 1 warm-up + 5 runs per prompt, median |
| Batching | 1, 8, 32 simultaneous requests (short prompt), 1 warm-up + 3 rounds, median (batchbench code from block 2.4) |
| Order | GPTQ → AWQ → FP16, one after another on the same GPU |
| Speed source | vLLM streams token counts, not timings → our clock: decode = tokens after the first ÷ time after the first; prefill ≈ prompt tokens ÷ TTFT (approximate) |

## 3. Measured results

### Single request (medians of 5)

| model | prompt (tokens) | TTFT ms | prefill tok/s ≈ | decode tok/s |
|---|---|---|---|---|
| GPTQ-Int4 | short (67) | 38 | 1764 | **87.7** |
| GPTQ-Int4 | long (506) | 194 | 2613 | 82.3 |
| AWQ | short (67) | 40 | 1664 | **80.4** |
| AWQ | long (508) | 208 | 2439 | 75.4 |
| FP16 | short (67) | 62 | 1075 | **9.3** ⚠️ |
| FP16 | long (508) | 219 | 2323 | 18.4 ⚠️ |

### Batching (medians of 3 rounds)

| model | users | total tok/s | per user tok/s | TTFT max ms |
|---|---|---|---|---|
| GPTQ | 1 | 84 | 85.6 | 38 |
| GPTQ | 8 | 542 | 75.5 | 199 |
| GPTQ | 32 | **1096** | **41.4** | 715 |
| AWQ | 1 | 76 | 77.5 | 40 |
| AWQ | 8 | 456 | 69.7 | 214 |
| AWQ | 32 | 916 | 38.5 | 778 |
| FP16 | 1 | 9.4 | 9.4 ⚠️ | 62 |
| FP16 | 8 | 214 | 28.3 | 252 |
| FP16 | 32 | 600 | 20.4 | 847 |

### vLLM's own memory report (from its log)

| model | weights | KV cache memory | KV cache size | "max concurrency at 4096 tokens" |
|---|---|---|---|---|
| GPTQ-Int4 | **1.95 GiB** | 10.34 GiB | 284,672 tokens | **69.5×** |
| AWQ | **1.95 GiB** | 10.34 GiB | 284,672 tokens | 69.5× |
| FP16 | **5.79 GiB** | 6.47 GiB | 172,032 tokens | 42.0× |

`nvidia-smi` showed ~12.9–13.2 GB for **all three**: that is vLLM's 90% reservation, not the model's need.

Kernel choice (log): GPTQ → `Using MarlinLinearKernel for AutoGPTQLinearMethod`; AWQ → `Using MarlinLinearKernel for AutoAWQMarlinLinearMethod`. Attention: `TRITON_ATTN` (no FlashAttention on compute 7.5).

### GPU clocks during each test (nvidia-smi, 1 s samples while busy)

| window | median SM clock | power | power-capped seconds | max temp |
|---|---|---|---|---|
| GPTQ tests | **1170 MHz** | 67 W | 47 / 47 | 71 °C |
| AWQ tests | **1020 MHz** | 66 W | 44 / 44 | 80 °C |
| FP16 single-user | **315 MHz** (min 300) | 57 W | 159 / 160 | 79 °C |
| FP16 8 + 32 users | 645 MHz | 66 W | 44 / 44 | 79 °C |

"Power-capped" = `clocks_event_reasons.active` bit `0x4` (software power cap) set. Max clock is 1590 MHz.

## 4. Findings

**F1 — The FP16 numbers are throttled, not FP16's real speed (measured).** During the FP16 single-user runs the GPU ran at **~315 MHz, 20% of its 1590 MHz maximum**, power-capped in 159 of 160 seconds. Decode fell run by run (18.8 → 10.5 → 9.3) as the clock fell. This also explains the "impossible" result that 8 users each got 28 tok/s while 1 user got 9.3: the clock was ~2× higher (645 MHz) during the batch rounds.
*Estimate (theory):* FP16 weights 5.79 GiB ÷ ~320 GB/s ≈ ~50 tok/s ceiling at full clocks.
*Why so low a clock? (hypothesis):* moving 3× more bytes per token (FP16 vs 4-bit) costs memory power, and the 70 W budget is shared, so the driver cut the SM clock. Running hot (79 °C) after two earlier models may add to it.

**F2 — My prediction was wrong: Marlin runs on the T4 (measured).** I said Marlin needs compute 8.0+, so the T4 would fall back to slower kernels. vLLM 0.34's log says it used `MarlinLinearKernel` for **both** GPTQ and AWQ. Newer vLLM versions support Marlin on Turing. Lesson: check the log, don't trust remembered limits.

**F3 — GPTQ vs AWQ is effectively a tie (measured + reasoning).** GPTQ decoded 9% faster (87.7 vs 80.4), but both used the **same Marlin kernel**, the weights are the same size (1.95 GiB), and the GPU clock was **13% lower** during the AWQ tests (1020 vs 1170 MHz). Clock difference explains the gap. *Not proven:* a fair re-run would alternate the order or lock clocks.

**F4 — 4-bit leaves 60% more room for users (measured).** Weights 1.95 vs 5.79 GiB → KV cache 10.34 vs 6.47 GiB → **69.5 vs 42** full-length (4096-token) users. Quantization buys concurrency, not only speed.

**F5 — vLLM batches far better than llama.cpp (measured; mixed variables).** At 32 users: vLLM GPTQ **1096 tok/s total, 41 tok/s per user, 715 ms worst TTFT**; llama.cpp Q4_K_M in [Exp 004](004-batching-t4.md): 466 / 17 / 1706 ms. **2.4× more throughput and every user is faster.** *Caveat:* engine AND 4-bit method both differ, and clocks differed between sessions. *Explanation:* vLLM pages its KV cache, captures CUDA graphs for each batch size (log: sizes 1, 2, 4, 8, 16, 24, 32, …), and uses chunked prefill.

**F6 — Single-user 4-bit: vLLM ≈ llama.cpp (measured; different sessions).** GPTQ 87.7 tok/s vs llama.cpp Q4_K_M 86 (Exp 004) / 62 (Exp 003). For one user, the engine matters little; for many users it matters a lot (F5).

**F7 — Answer quality looks the same (observation, not an evaluation).** All three gave correct, similar answers about payment callbacks (texts in `runs.csv`). A real quality comparison needs an eval set (Phase 7).

**F8 — The T4 is power-limited all the time.** Every busy second of the run was power-capped, and clocks never stayed at 1590 MHz. This is the most likely explanation of the 86 vs 62 tok/s puzzle in Exp 004 (F7) and the decode drift in Exp 002. *Rule from now on:* log clocks with every GPU benchmark, and report clocks next to speeds.

## 5. Trade-offs

1. **GPTQ vs AWQ:** same size, same kernel, same speed here. Choose by quality on your own eval set and by tool support, not by speed.
2. **4-bit vs FP16:** 3× less weight memory → 1.6× more concurrent users and less memory traffic per token; costs a small quality risk and a calibration step.
3. **vLLM vs llama.cpp:** vLLM is far better for many users on a GPU (F5); llama.cpp is simpler, runs on CPUs/Macs, and starts in seconds (vLLM: ~2.5 min start-up for FP16, including compilation and CUDA graph capture).
4. **`--gpu-memory-utilization`:** high = more KV pages = more users, but nothing else can share the GPU and `nvidia-smi` stops telling you what the model needs.

## 6. Failure scenarios

| Scenario | Symptom | Fix / mitigation |
|---|---|---|
| Power/thermal throttling | speed falls run after run; impossible comparisons (F1) | log clocks + reasons; cool-down between runs; alternate order; lock clocks where allowed |
| Reading VRAM from nvidia-smi with vLLM | every model "uses" 13 GB | read vLLM's "Model loading took" and "KV cache" lines |
| BF16 model on a T4 | vLLM refuses or warns | `--dtype float16` |
| Out of KV pages | requests wait in queue; TTFT jumps | fewer users, shorter max-model-len, 4-bit weights, or KV-cache quantization |
| Slow start-up | 2–3 min before the first request | keep the server running; readiness checks via `/health` |

## 7. Limitations

- One GPU type, one model size, one session; models ran in a fixed order (GPTQ → AWQ → FP16) while the GPU heated up.
- FP16 numbers are throttled (F1): **not** a valid FP16 speed.
- Speeds use our clock (vLLM sends no engine timings); prefill tok/s is approximate.
- No quality evaluation yet (F7).
- Cross-engine comparisons (F5, F6) mix engine, quant method and session.

## 8. Interview questions

**Q: GPTQ, AWQ, GGUF — what's the difference?**
A: GGUF is a file format (llama.cpp). GPTQ and AWQ are 4-bit quantization methods that use calibration data: GPTQ rounds weights column by column and compensates the error in the remaining weights; AWQ finds the weights tied to large activations and scales them to protect them. In my test on vLLM both were 1.95 GiB and ran on the same Marlin kernel at about the same speed.

**Q: Which would you pick?**
A: On speed they tied once I accounted for GPU clocks. I'd pick by quality on our own eval set and by tooling, and measure on the target GPU.

**Q: What did quantization buy you on vLLM?**
A: Memory headroom: weights went from 5.79 to 1.95 GiB, so vLLM's KV cache grew from 6.5 to 10.3 GiB, which is 42 vs 69 full-context users.

**Q: Your FP16 number looks wrong. Why?**
A: It was. The GPU log shows the T4 at about 300 MHz, power-capped, during those runs. Decode dropped as the clock dropped. I report it as throttled, not as FP16's speed. Since then I log clocks with every benchmark.

**Q: Why is vLLM so much better with 32 users?**
A: Paged KV cache (memory allocated in blocks as needed), CUDA graphs per batch size, and a scheduler built for continuous batching. 32 users got 1096 tok/s on vLLM vs 466 on llama.cpp, but the 4-bit method also changed, so I don't attribute all of it to the engine.

**Q: Something you got wrong?**
A: I predicted no Marlin kernels on a T4 (compute 7.5). The vLLM log showed Marlin in use. Support changes between versions, so I read the logs instead of trusting remembered limits.
