# Experiment 002 — Same model, CPU vs GPU (Ollama on a Tesla T4)

- **Phase / block:** 2 / 2.2
- **Run:** [`inference-lab/results/20261201-141619-kaggle-t4/`](../../inference-lab/results/20261201-141619-kaggle-t4/) + `gpu_log.csv` (nvidia-smi every 1 s)
- **Compared with:** [Experiment 001](001-ollama-vs-llamacpp-q4-vs-q8.md) (Parrot laptop CPU)

> **Measured** = from the run files. **Explanation / hypothesis** = reasoning, not measurement.

## 1. The question

What does a GPU change, when **only the hardware changes**?

## 2. Setup — what is the same, what changes

| | Laptop (Exp. 001) | Kaggle (this run) |
|---|---|---|
| Model files | Q4 `sha256-5ee4f07c…` · Q8 `sha256-4420ccb0…` | **same hashes** (checked in the notebook) |
| Engine | Ollama 0.40.16 | Ollama 0.40.16 (pinned) |
| Benchmark | localbench, same `config.toml` | same commit, same `config.toml` |
| Settings | ctx 4096, temp 0, 128 tokens, 1 warm-up + 5 runs, median | identical |
| **Hardware** | i7-1185G7 CPU, 4 cores, ~15 GiB RAM | **Tesla T4** (GPU 0 only, `CUDA_VISIBLE_DEVICES=0`), 4 vCPU Xeon, 31 GiB RAM |

GPU facts (block 2.1): Tesla T4, 15360 MiB VRAM (14.6 GiB usable), compute capability 7.5, driver 580 (CUDA ≤ 13.0), 70 W power cap. Ollama reported `library=CUDA … cuda_v13` and `100% GPU`.

## 3. Measured results (medians)

| quant | prompt | TTFT ms | prefill tok/s | decode tok/s | VRAM peak |
|---|---|---|---|---|---|
| Q4_K_M | short (~67) | 56.7 | 1412 | 65.2 | 2191 MiB |
| Q4_K_M | long (~506) | 256.4 | 2160 | 57.4 | 2191 MiB |
| Q8_0 | short | 55.6 | 1311 | 50.3 | 3491 MiB |
| Q8_0 | long | 242.8 | 2309 | 46.1 | 3491 MiB |

GPU during the run: peak utilisation 97%, peak power **69.2 W (cap 70 W)**. Cached tokens ≤ 5 (prefix cache defeated). Warm-up runs discarded (first Q8 request: TTFT 14.8 s).

## 4. CPU vs GPU

| | Laptop CPU | T4 GPU | GPU faster by |
|---|---|---|---|
| Decode Q4 (short) | 10.93 | 65.2 | **6.0×** |
| Decode Q8 (short) | 6.63 | 50.3 | **7.6×** |
| Prefill Q4 (long) | 68.6 | 2160 | **31×** |
| TTFT Q4 short | 1001 ms | 57 ms | 17× |
| TTFT Q4 long | 7352 ms | 256 ms | **29×** |

## 5. Findings

**F1 — The GPU helps prefill far more than decode (31× vs 6–8×).**
*Explanation:* prefill is compute-bound (many tokens per weight read); the T4 has thousands of cores and FP16 tensor cores. Decode is memory-bound (all weights read per token), so it improves roughly with memory bandwidth (laptop RAM ~tens of GB/s vs T4 GDDR6 ~320 GB/s spec).

**F2 — Quantization matters less for decode on the GPU.** Q4 → Q8 decode: **1.30× slower on GPU** vs **1.65× on CPU** (file ratio 1.70×).
*Hypothesis:* with fast VRAM, fixed costs per token (kernel launches, dequantising Q4_K blocks, CPU↔GPU sync) become a bigger share, so bytes read no longer dominate.

**F3 — On the GPU, Q8 prefill is as fast as Q4** (2309 vs 2160 tok/s; on CPU Q8 was 1.75× slower).
*Explanation:* GPU prefill is limited by compute, not by the size of the weights.

**F4 — Long prompts cost more decode speed on the GPU (−12%) than on the CPU (−5%).**
*Hypothesis:* the weight-reading part got much faster, so attention over the KV cache is a bigger share of each token. (Partly confounded with F5: long runs came after short runs.)

**F5 — Decode drifts down run after run** (Q4 short: 67.4 → 62.5 tok/s), while power peaks at 69.2 W of a 70 W cap.
*Hypothesis:* power-cap / thermal clock throttling — the GPU version of the laptop-on-battery effect. **Not proven:** clocks and throttle reasons were not logged (`nvidia-smi -q -d PERFORMANCE` would show it).

**F6 — The first request on a GPU is very slow** (0.5 tok/s in a quick test; TTFT 14.8 s for the first Q8 request), then fast.
*Explanation:* one-time CUDA initialisation / kernel loading lands in the first request. This is why warm-up runs are discarded — a single first run would have been 100× wrong.

**F7 — VRAM follows model size:** Q4 2191 MiB, Q8 3491 MiB (+1.3 GiB ≈ file difference). Q4's 2.2 GB matches the Phase 1 estimate (weights + 144 MiB KV + buffers).

## 6. Trade-offs

1. **GPU vs CPU:** 6–30× faster, but costs money, power (70 W card) and availability (free Colab disconnected; Kaggle has weekly quotas). A CPU is fine for one user and short prompts; a GPU is needed for long prompts (RAG) and many users.
2. **Q4 vs Q8 on GPU:** Q8 loses only ~23% decode speed on the GPU and has better quality — with enough VRAM, Q8 becomes much more attractive than on CPU.
3. **Pinning to one GPU:** clean single-GPU numbers, but leaves the second T4 idle (used later for multi-GPU, block 2.6).

## 7. Failure scenarios seen

| Scenario | Symptom | Diagnosis |
|---|---|---|
| Runtime without GPU (Colab CPU) | `nvidia-smi: command not found`, `Torch not compiled with CUDA` | no driver → nothing above it can work |
| Kaggle blocks `!cmd &` | `Background processes not supported` | start servers with `subprocess.Popen` |
| Session reset | `Connection refused` on :11434, empty `ollama show` | server process died → restart; 2 errors, 1 root cause |
| First request after load | 0.5 tok/s | warm-up, not real speed |

## 8. Limitations

- One GPU model (T4, 2018, compute 7.5); newer GPUs (8.0+) have BF16, FlashAttention 2, faster memory.
- Ollama only; llama.cpp on GPU is block 2.3.
- GPU clocks/throttling not logged (F5 is a hypothesis).
- localbench records host memory (`/proc`) but not VRAM; VRAM comes from `gpu_log.csv`.
- Shared cloud VM: other tenants may affect results.

## 9. Interview questions

**Q: How much faster is a GPU for LLM inference?**
A: It depends on the phase. On the same Q4 file, a T4 was 6× faster at decode but 31× faster at prefill than my laptop CPU, because prefill is compute-bound and decode is memory-bound.

**Q: Does quantization still matter on a GPU?**
A: Yes for memory (Q8 used 1.3 GiB more VRAM), less for speed: Q8 decode was only 1.3× slower on the T4 versus 1.65× on CPU, and prefill speed was the same.

**Q: Your first GPU request was 0.5 tok/s. What happened?**
A: One-time CUDA initialisation landed in the first request. After warm-up it was ~70 tok/s. That's why the benchmark discards warm-up runs and reports medians.

**Q: How do you know the model actually ran on the GPU?**
A: `ollama ps` showed 100% GPU, `nvidia-smi` showed 2.2 GiB used and ~97% utilisation, the hidden second GPU stayed at 3 MiB, and the speed was 6× the CPU.

**Q: Why might throughput drop during a long benchmark on a T4?**
A: The T4 is a passively cooled 70 W card; my log shows power at 69.2 W, so it likely throttles clocks at the power cap. I'd confirm with `nvidia-smi -q -d PERFORMANCE` (throttle reasons).
