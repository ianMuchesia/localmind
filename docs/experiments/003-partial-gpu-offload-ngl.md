# Experiment 003 — Partial GPU offload: how many layers on the GPU?

- **Phase / block:** 2 / 2.3
- **Run:** [`inference-lab/results/20261202-093804-kaggle-t4-ngl/`](../../inference-lab/results/20261202-093804-kaggle-t4-ngl/) (llama-server logs kept locally, git-ignored; key lines quoted below)
- **Cells:** [kaggle-cells-2.3.md](../../gpu-and-quantization-lab/cuda/kaggle-cells-2.3.md)

> **Measured** = run files and llama.cpp's own log lines. **Explanation / hypothesis** = reasoning.

## 1. The question

If a model doesn't fit fully in VRAM, you can put **some layers** on the GPU and the rest on the CPU (`-ngl N`). What does each layer cost in VRAM, and what does it buy in speed?

## 2. Setup

| | |
|---|---|
| Hardware | Kaggle, Tesla T4 (GPU 0 only, `CUDA_VISIBLE_DEVICES=0`), 4 vCPU Xeon 2.0 GHz, 31 GiB RAM |
| Engine | llama.cpp **commit 2924a0e** (same as both laptops), built on Kaggle with CUDA 13.0 for compute 7.5 only (`-DCMAKE_CUDA_ARCHITECTURES=75`), 37.7 min build |
| Model | Qwen2.5-3B-Instruct **Q4_K_M**, blob `sha256-5ee4f07c…` (same file as laptops) |
| Settings | ctx 4096, 4 threads, batch/ubatch 512, 1 slot, temp 0, 128 tokens, 1 warm-up + 5 runs, median |
| Variable | `--n-gpu-layers` = 0, 9, 18, 27, 99 — a fresh llama-server per value |

## 3. Measured results (medians)

| ngl | prompt | TTFT ms | prefill tok/s | decode tok/s | VRAM MiB |
|---|---|---|---|---|---|
| 0 | short | 481 | 132 | **8.41** | 223 |
| 0 | long | 695 | 748 | 7.78 | 279 |
| 9 | short | 382 | 163 | **11.26** | 905 |
| 9 | long | 590 | 888 | 10.52 | 911 |
| 18 | short | 289 | 223 | **15.13** | 1325 |
| 18 | long | 501 | 1046 | 14.15 | 1331 |
| 27 | short | 189 | 346 | **23.24** | 1725 |
| 27 | long | 410 | 1282 | 23.01 | 1731 |
| 99 | short | 45 | 1784 | **61.87** | 2193 |
| 99 | long | 227 | 2388 | 63.19 | 2199 |

### llama.cpp's own memory report (from the server logs)

| ngl | "offloaded" | GPU weights | CPU weights | KV cache GPU / CPU | CUDA compute buffer |
|---|---|---|---|---|---|
| 0 | 0/37 | — | 1834.8 MiB | 0 / 144 MiB | 102.6 MiB |
| 9 | 9/37 | 608.4 MiB | 1469.8 MiB | 32 / 112 | 102.6 |
| 18 | 18/37 | 997.6 MiB | 1080.6 MiB | 68 / 76 | 102.6 |
| 27 | 27/37 | 1392.7 MiB | 685.6 MiB | 104 / 40 | 102.6 |
| 99 | 37/37 | 1834.8 MiB | 243.4 MiB | 144 / 0 | 84.5 |

`flash_attn = auto` in all runs.

## 4. Findings

**F1 — VRAM grows steadily; speed does not.** Half the layers on the GPU gave only **1.8×** the all-CPU decode speed; three quarters gave 2.8×; all layers gave **7.4×**.

**F2 — A simple "times add up" model predicts the speeds within ~5%.**
Each token passes through every layer, so time per token = CPU-layer time + GPU-layer time:
`t(f) = (1−f)·t_cpu + f·t_gpu`, with `t_cpu = 1/8.41 = 119 ms`, `t_gpu = 1/61.87 = 16 ms`, f = fraction on GPU.

| ngl | predicted tok/s | measured |
|---|---|---|
| 9 | 10.7 | 11.3 |
| 18 | 14.8 | 15.1 |
| 27 | 23.9 | 23.2 |

It averages **times**, not speeds — so the slow CPU part dominates (same idea as Amdahl's law).

**F3 — The KV cache is exactly 144 MiB**, as calculated by hand in Phase 1 (36 layers × 2 KV heads × 128 dims × 2 (K,V) × 2 bytes × 4096 tokens). It moves to the GPU 4 MiB per offloaded layer.

**F4 — llama.cpp counts 37 offloadable layers: 36 transformer blocks + the output head.** The output head (~257 MiB, vocab 151,936 × 2048) is offloaded first. That is why the first VRAM step (0 → 9) is larger (+682 MiB) than the next ones (+400–470 MiB). Each transformer block ≈ **44 MiB** of Q4_K_M weights (+4 MiB KV).

**F5 — The token embedding table stays on the CPU even at ngl=99** (243 MiB `CPU_Mapped`): it is a lookup, not heavy maths.

**F6 — "ngl=0" on a CUDA build is not pure CPU.** VRAM 223 MiB, a 102.6 MiB CUDA compute buffer, and long-prompt prefill at 748 tok/s (pure CPU would be ~40–70). *Explanation:* the CUDA build sends large prefill matrix multiplications to the GPU even when no layers are offloaded ("op offload", disabled with `--no-op-offload`). Decode (one token) stays on the CPU, so decode is the honest CPU number.

**F7 — llama.cpp vs Ollama, all on GPU** (Ollama numbers from [Experiment 002](002-cpu-vs-gpu-ollama-t4.md)): decode short 61.9 vs 65.2, decode long **63.2 vs 57.4**, prefill long **2388 vs 2160**, TTFT short **45 vs 57 ms**. Same ballpark; upstream llama.cpp is a newer version than Ollama's bundled runner. Unlike the Ollama run, decode did not drift down here (shorter run; power-throttling hypothesis in Exp. 002 still unproven).

## 5. Trade-offs

1. **Partial offload vs a smaller model/quant:** partial offload lets a too-big model run, but 25% of layers on CPU cost ~60% of the speed. Often a smaller quant (e.g. Q4 instead of Q8) that fits **fully** in VRAM is the better choice.
2. **VRAM for weights vs VRAM for KV cache:** every layer moved to the GPU uses ~48 MiB; that same VRAM could hold more context or more parallel users (block 2.4).
3. **CUDA build vs CPU build on a CPU-only path:** the CUDA build quietly uses the GPU for prefill even at ngl=0 — faster, but it makes "CPU" numbers misleading unless op offload is disabled.

## 6. Failure scenarios seen

| Scenario | Symptom | Fix |
|---|---|---|
| CUDA driver library not found at build time | `Target "ggml-cuda" links to: CUDA::cuda_driver but the target was not found` | `-DCUDA_cuda_driver_LIBRARY=/usr/local/nvidia/lib64/libcuda.so` |
| Session reset during long work | build folder gone, `getcwd` errors | keep the session alive; clone-if-missing cells |
| Long build | 37.7 min on 4 cores | build only `llama-server`, only for sm_75 |

## 7. Limitations

- One model, one quant (Q4_K_M), one GPU type, single request.
- The Kaggle CPU (4 vCPU Xeon) is slower than the laptop CPU (8.4 vs 10.8 tok/s decode), so the CPU side of the curve is Kaggle-specific.
- `ngl=0` is not pure CPU (F6); op offload was left on.

## 8. Interview questions

**Q: What happens if a model doesn't fit in VRAM?**
A: You can offload only some layers to the GPU. In my test, half the layers on a T4 gave only 1.8× speed-up, all layers 7.4×. Time per token is the sum of CPU-layer and GPU-layer time, so the CPU part dominates. A smaller quant that fits fully is often better.

**Q: How much VRAM does each layer need?**
A: For Qwen2.5-3B Q4_K_M, about 44 MiB of weights plus 4 MiB of KV cache per layer at 4k context. The output head is ~257 MiB and is offloaded first.

**Q: Your hand-calculated KV cache — was it right?**
A: Yes: llama.cpp reported exactly 144.00 MiB, matching 36 × 2 KV heads × 128 × 2 × 2 bytes × 4096.

**Q: With `-ngl 0`, is inference pure CPU?**
A: Not on a CUDA build: it still used 223 MiB of VRAM and the GPU for large prefill batches. Decode stayed on the CPU. You need `--no-op-offload` (or a CPU build) for a pure CPU measurement.
