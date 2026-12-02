# Experiment 006 — Tensor parallelism: one model split over 2 T4 GPUs

- **Phase / block:** 2 / 2.6
- **Run:** [`gpu-and-quantization-lab/vllm-quant/results/20261202-140713-kaggle-t4x2-vllm/`](../../gpu-and-quantization-lab/vllm-quant/results/20261202-140713-kaggle-t4x2-vllm/) (includes `gpu_log_2.6.csv` for both GPUs; vLLM logs local, git-ignored, key lines quoted)
- **Script:** [vllmbench.py](../../gpu-and-quantization-lab/vllm-quant/vllmbench.py) `--tp 1,2` · **Cells:** [kaggle-cells-2.6.md](../../gpu-and-quantization-lab/tensor-parallelism/kaggle-cells-2.6.md)

> **Measured** = run files, vLLM's log, nvidia-smi. **Estimate / hypothesis** = reasoning, marked as such.

## 1. The question

**Tensor parallelism (TP)** cuts every layer across GPUs: attention heads split (16 → 8 + 8, KV heads 2 → 1 + 1), FFN neurons split (11,008 → 5,504 + 5,504). After attention and after the FFN the GPUs **all-reduce** (add their partial results and share): 2 × 36 = **72 all-reduces per token**.

Does splitting Qwen2.5-3B over two T4s make it faster, and for whom?

## 2. Setup

| | |
|---|---|
| Hardware | Kaggle **2 × Tesla T4**, link **PHB** (`nvidia-smi topo -m`: through PCIe and the CPU host bridge, no NVLink), 4 vCPU Xeon |
| Engine | vLLM 0.34.0, NCCL 2.30.7 (FlashInfer all-reduce disabled for world_size=2, per log) |
| Model | `Qwen2.5-3B-Instruct-GPTQ-Int4` rev `68c42760`, Marlin kernel |
| Settings | same as Exp 005: fp16, max-model-len 4096, gpu-mem-util 0.9, prefix cache off, temp 0, 128 tokens; 1 warm-up + 5 runs; batching 1/8/32 users × (1 warm-up + 3 rounds) |
| Variable | `--tensor-parallel-size` 1 (GPU 0 only) then 2 (GPU 0 + 1) |

## 3. Measured results

| | TP=1 (1 GPU) | TP=2 (2 GPUs) | ratio |
|---|---|---|---|
| decode short, tok/s | 89.7 | **135.6** | 1.51× |
| decode long, tok/s | 84.0 | **128.7** | 1.53× |
| TTFT short, ms | 38.6 | 40.3 | 1.04× (slower) |
| TTFT long, ms | 189.9 | 146.7 | 0.77× |
| prefill long ≈ tok/s | 2670 | 3457 | 1.29× |
| 1 user total tok/s | 85.9 | 128.5 | 1.50× |
| 8 users total tok/s | 556 | 762 | 1.37× |
| 32 users total tok/s | 1126 | 1485 | **1.32×** |
| 32 users, per user tok/s | 40.9 | 58.6 | 1.43× |
| 32 users, TTFT max ms | 699 | 586 | |

### vLLM's memory report

| | TP=1 | TP=2 |
|---|---|---|
| weights per GPU | 1.95 GiB | **0.97 GiB** (half) |
| KV cache memory | 10.67 GiB | 11.62 GiB per GPU |
| KV cache size | 286,720 tokens | **606,208 tokens** |
| max concurrency @ 4096 | 70× | **148×** |

### GPU clocks while busy (1 s samples)

| run | GPU | median SM clock | power | power-capped |
|---|---|---|---|---|
| TP=1 | 0 | **1230 MHz** | 68 W | 44/44 s |
| TP=2 | 0 | **1335 MHz** | 67 W | 33/34 s |
| TP=2 | 1 | **1440 MHz** | 68 W | 33/34 s |

## 4. Findings

**F1 — TP made one user ~1.5× faster, not 2× (measured).** Decode 89.7 → 135.6 tok/s.
*Estimate:* 1 GPU = 11.1 ms per token; perfect split = 5.6 ms; measured 7.4 ms → ~1.8 ms extra ≈ **~25 µs per all-reduce** (72 per token). This sits inside the 20–50 µs I estimated beforehand for PCIe — but see F2.

**F2 — Clocks were higher during TP=2, so part of the gain is clock, not TP (measured).** GPU 0 ran 1230 MHz at TP=1 but 1335 MHz at TP=2 (+9%); GPU 1 ran 1440 MHz. In lockstep, the slower GPU (GPU 0) sets the pace. Corrected crudely for clock, the pure TP gain is ~**1.4×**, and the per-all-reduce cost is higher than 25 µs.
*Hypothesis:* each GPU does half the work per token, so it needs less power and is throttled less — **two 70 W budgets instead of one**. On power-capped GPUs this is a real side benefit of TP.

**F3 — TP helps less as users grow (measured).** Gain 1.50× → 1.37× → 1.32× for 1 → 8 → 32 users. *Explanation:* each all-reduce carries one vector per user, so with 32 users the messages are 32× larger and the communication share grows.

**F4 — TP pools memory: 2.1× more users fit (measured).** Weights halve per GPU and the KV cache is split by heads, so the total KV cache grew from 286,720 to **606,208 tokens** (70 → 148 full-context users).

**F5 — Short prompts gain nothing in TTFT (measured).** 38.6 → 40.3 ms: with 67 tokens, the fixed costs (communication, scheduling) outweigh the halved compute. Long prompts (507 tokens) gained: 190 → 147 ms.

**F6 — For a model that fits on one GPU, copies should beat TP for throughput (estimate, not measured).** Two independent copies (data parallelism) ≈ 2 × 1126 = **~2250 tok/s** at 32 users each, with no communication, vs **1485** with TP. TP wins on **per-user latency** (135 vs 90 tok/s) and on **models that don't fit** on one GPU.

## 5. Trade-offs

1. **TP vs data parallelism (copies):** TP = lower latency per user + pooled memory, but communication every layer. Copies = near-linear throughput, no communication, but each GPU must hold the whole model.
2. **Interconnect:** over PCIe (PHB) each all-reduce costs tens of µs; NVLink is much faster. TP across slow links scales badly; across nodes (network) it is usually avoided — pipeline parallelism is used there instead.
3. **TP size vs model shape:** TP must divide the heads and neurons evenly (16 heads, 2 KV heads → TP ≤ 2 without duplicating KV heads for this model).
4. **Start-up and complexity:** TP=2 needs 2 worker processes + NCCL; more things can fail (NCCL init, one GPU throttled slows both).

## 6. Failure scenarios

| Scenario | Symptom | Mitigation |
|---|---|---|
| One GPU throttled or slower | whole TP group runs at the slowest GPU's speed | monitor every GPU's clocks; identical GPUs and cooling |
| One GPU fails | the whole model instance is down (copies would lose only half capacity) | health checks, restart; copies for availability |
| NCCL init / P2P problems | start-up hangs or errors | check `nvidia-smi topo -m`; NCCL debug logs (`NCCL_DEBUG=INFO`) |
| TP size doesn't divide heads | vLLM refuses to start | choose TP that divides attention and KV heads |

## 7. Limitations

- One model (3B, fits on one GPU), one pair of T4s over PCIe, one session.
- Clocks differed between TP=1 and TP=2 (F2); the "pure TP" number is a crude correction.
- Data parallelism (F6) is an estimate, not measured.
- No per-layer timing (needs Nsight Systems).

## 8. Interview questions

**Q: How does tensor parallelism split a transformer?**
A: Attention is split by heads (each GPU computes its heads and keeps their KV cache); the FFN is split by neurons. After attention and after the FFN the GPUs do an all-reduce to sum their partial results. That's two all-reduces per layer, 72 per token for a 36-layer model.

**Q: What speed-up did you get?**
A: On two T4s over PCIe, single-user decode went from 90 to 136 tok/s, about 1.5×, part of it from higher clocks. With 32 users only 1.32×, because the all-reduce messages grow with batch size.

**Q: Tensor parallelism or data parallelism?**
A: If the model fits on one GPU and the goal is throughput, run copies: no communication, close to 2× with two GPUs. Use TP when the model doesn't fit on one GPU, or when per-user latency matters. TP also pools memory: my KV capacity went from 70 to 148 full-context users.

**Q: Why not 2×?**
A: Communication. Every layer waits for an all-reduce over PCIe, and the GPUs run in lockstep, so the slower one sets the pace.

**Q: What would change with NVLink?**
A: All-reduce latency drops a lot, so TP scales closer to linear. That's why large models are served with TP inside an NVLink-connected node and pipeline parallelism across nodes.
