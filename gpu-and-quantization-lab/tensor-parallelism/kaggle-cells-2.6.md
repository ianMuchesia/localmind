# Kaggle cells — block 2.6 (tensor parallelism: 1 vs 2 T4 GPUs)

Session: **GPU T4 x2**, internet ON. vLLM already installed by [2.5 Cell 1](../vllm-quant/kaggle-cells-2.5.md) (re-run it in a new session).
Code: [vllmbench.py](../vllm-quant/vllmbench.py) with `--tp 1,2`.

## Cell 4: link between the GPUs, clock logger on BOTH GPUs, run

```python
%cd /kaggle/working
import subprocess
!nvidia-smi --query-gpu=index,name,clocks.sm,temperature.gpu,power.draw --format=csv
!nvidia-smi topo -m
fields = "timestamp,index,clocks.sm,clocks.mem,power.draw,temperature.gpu,utilization.gpu,memory.used,clocks_event_reasons.active"
gpu_log = open("/kaggle/working/gpu_log_2.6.csv", "w")
logger = subprocess.Popen(["nvidia-smi", "-i", "0,1", f"--query-gpu={fields}", "--format=csv", "-l", "1"],
                          stdout=gpu_log, stderr=subprocess.STDOUT)
print("gpu logger pid:", logger.pid)
%cd /kaggle/working/localmind
!git pull -q && git log --oneline -1
!CUDA_VISIBLE_DEVICES=0,1 BENCH_MACHINE_LABEL=kaggle-t4x2 python gpu-and-quantization-lab/vllm-quant/vllmbench.py --models gptq --tp 1,2 --slots 1,8,32
```

`nvidia-smi topo -m` prints how GPU0 and GPU1 are connected (e.g. `PHB`/`NODE`/`SYS` = through PCIe and the CPU, `NV#` = NVLink).

## Cell 5: save and download IMMEDIATELY

```python
%cd /kaggle/working
logger.terminate()
!cp /kaggle/working/gpu_log_2.6.csv $(ls -d localmind/gpu-and-quantization-lab/vllm-quant/results/*kaggle-t4x2-vllm | tail -1)/
!cd localmind/gpu-and-quantization-lab/vllm-quant && zip -qr /kaggle/working/kaggle-t4x2-tp-results.zip results/*kaggle-t4x2-vllm
!ls -la /kaggle/working/kaggle-t4x2-tp-results.zip
```
