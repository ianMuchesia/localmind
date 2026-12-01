# Kaggle notebook cells — blocks 2.1 & 2.2

Platform: Kaggle notebook, **Accelerator: GPU T4 x2**, **Internet: On** (needs phone verification).
Run the cells in order. Results: [Experiment 002](../../docs/experiments/002-cpu-vs-gpu-ollama-t4.md).

Kaggle differences from Colab: no `/content` (use `/kaggle/working`); `!command &` is not allowed (start servers with `subprocess.Popen`); a session reset kills background servers.

## 2.1 — GPU check

```python
!echo "=== GPU (driver view) ===";  nvidia-smi || echo "NO NVIDIA DRIVER"
!echo "=== CUDA compiler ===";      nvcc --version | tail -2 || echo "no nvcc"
!echo "=== CPU / RAM / DISK ===";   lscpu | grep 'Model name'; nproc; free -h; df -h / | tail -1
import torch
print("CUDA available :", torch.cuda.is_available())
print("PyTorch CUDA   :", torch.version.cuda)
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print("GPU            :", p.name)
    print("VRAM total     : %.1f GiB" % (p.total_memory / 1024**3))
    print("Compute cap.   :", f"{p.major}.{p.minor}")
```

## 2.2 — Cell A: install (pinned) + start Ollama on GPU 0 only (safe to re-run)

```python
import os, subprocess, time, json, urllib.request, shutil

def ollama_up():
    try:
        return json.loads(urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2).read())["version"]
    except Exception:
        return None

if shutil.which("ollama") is None:
    subprocess.run("apt-get -qq install -y zstd pciutils lshw > /dev/null; "
                   "curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.40.16 sh", shell=True)

if ollama_up() is None:
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0")   # one GPU: clean single-GPU numbers
    log = open("/kaggle/working/ollama.log", "a")
    server = subprocess.Popen(["ollama", "serve"], stdout=log, stderr=subprocess.STDOUT, env=env)
    for _ in range(30):
        if ollama_up(): break
        time.sleep(1)

print("Ollama server version:", ollama_up() or "NOT RUNNING")
!grep -iE "inference compute" /kaggle/working/ollama.log | tail -1
```

## 2.2 — Cell B: pull the same models, prove byte-identical

```python
!ollama pull qwen2.5:3b
!ollama pull qwen2.5:3b-instruct-q8_0
expected = {"qwen2.5:3b": "5ee4f07c", "qwen2.5:3b-instruct-q8_0": "4420ccb0"}   # laptop hashes
import subprocess
for tag, want in expected.items():
    mf = subprocess.run(["ollama", "show", "--modelfile", tag], capture_output=True, text=True).stdout
    blob = [l for l in mf.splitlines() if l.startswith("FROM ")][0].split("sha256-")[1]
    print(f"{tag:28s} {blob[:8]}… expected {want}… ->", "SAME" if blob.startswith(want) else "DIFFERENT")
```

## 2.2 — Cell C: localbench + nvidia-smi logger

```python
import subprocess, csv
!rm -rf /kaggle/working/localmind && git clone -q https://github.com/ianMuchesia/localmind.git /kaggle/working/localmind
gpu_log = open("/kaggle/working/gpu_log.csv", "w")
mon = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,index,memory.used,utilization.gpu,power.draw",
                        "--format=csv,noheader", "-l", "1"], stdout=gpu_log)
%cd /kaggle/working/localmind/inference-lab/benchmarks
!BENCH_MACHINE_LABEL=kaggle-t4 python -m localbench --engines ollama
mon.terminate()
rows = [r for r in csv.reader(open("/kaggle/working/gpu_log.csv")) if len(r) == 5 and r[1].strip() == "0"]
print("GPU0 peak memory:", max(int(r[2].split()[0]) for r in rows), "MiB")
print("GPU0 peak util  :", max(int(r[3].split()[0]) for r in rows), "%")
print("GPU0 peak power :", max(float(r[4].split()[0]) for r in rows), "W")
!cd /kaggle/working && zip -qr kaggle-t4-results.zip localmind/inference-lab/results gpu_log.csv
```

Download `kaggle-t4-results.zip` from the Output panel and copy the new results folder into `inference-lab/results/`.
