# Kaggle cells — block 2.5 (GPTQ vs AWQ vs FP16 on vLLM)

Session: **GPU T4 x2**, internet **ON**. We use GPU 0 only (`CUDA_VISIBLE_DEVICES=0`).

## Cell 1: GPU facts, clock logger, vLLM install

```python
%cd /kaggle/working
import subprocess, sys
!nvidia-smi -i 0 --query-gpu=name,driver_version,memory.total,power.limit,clocks.max.sm,clocks.sm,temperature.gpu --format=csv
help_txt = subprocess.run(["nvidia-smi", "--help-query-gpu"], capture_output=True, text=True).stdout
reason = "clocks_event_reasons.active" if "clocks_event_reasons.active" in help_txt else "clocks_throttle_reasons.active"
print("throttle field:", reason)
fields = f"timestamp,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,memory.used,{reason}"
gpu_log = open("/kaggle/working/gpu_log_2.5.csv", "w")
logger = subprocess.Popen(["nvidia-smi", "-i", "0", f"--query-gpu={fields}", "--format=csv", "-l", "1"],
                          stdout=gpu_log, stderr=subprocess.STDOUT)
print("gpu logger pid:", logger.pid)
!pip install -q vllm 2>&1 | tail -5
!python -c "import vllm, torch; print('vllm', vllm.__version__); print('torch', torch.__version__, 'cuda', torch.version.cuda); print('GPU', torch.cuda.get_device_name(0), 'compute', torch.cuda.get_device_capability(0))"
```

Measured 2026-12-02: Tesla T4, driver 580.178.04, 70 W limit, max SM clock 1590 MHz, vllm 0.34.0, torch 2.14.0+cu130.

## Cell 2: get the code, run vllmbench

```python
%cd /kaggle/working
!rm -rf localmind && git clone -q --depth 1 https://github.com/ianMuchesia/localmind.git
%cd /kaggle/working/localmind
!CUDA_VISIBLE_DEVICES=0 BENCH_MACHINE_LABEL=kaggle-t4 python gpu-and-quantization-lab/vllm-quant/vllmbench.py --models gptq,awq,fp16 --slots 1,8,32
```

Each model: download (~2 GB for 4-bit, ~6 GB for FP16), vLLM start-up (1-5 min), 6 requests per prompt, then the batching rounds.

## Cell 3: save everything, then download IMMEDIATELY

```python
%cd /kaggle/working
logger.terminate()
!cp /kaggle/working/gpu_log_2.5.csv localmind/gpu-and-quantization-lab/vllm-quant/results/*/ 2>/dev/null; ls localmind/gpu-and-quantization-lab/vllm-quant/results/*/
!cd localmind/gpu-and-quantization-lab/vllm-quant && zip -qr /kaggle/working/kaggle-t4-vllm-results.zip results
!ls -la /kaggle/working/kaggle-t4-vllm-results.zip
```

Then Output panel → `kaggle-t4-vllm-results.zip` → Download (block 2.4's zip was lost because the session ended first).
