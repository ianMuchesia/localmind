# Kaggle cells — block 4.6 (agent exam on GPU)

Platform: Kaggle notebook, **Accelerator: GPU T4 x2**, **Internet: On**. Run the cells in order.
Same Ollama setup as Phase 2 and block 3.9b. Only GPU 0 is used (`CUDA_VISIBLE_DEVICES=0`).

Use Kaggle for the FULL exam (reports take ~1 min each on the laptop CPU).
Use the laptop for `--classify-only` (~30 s) while changing CLASSIFY.

## Cell A — install (pinned) + start Ollama on GPU 0 (safe to re-run)

```python
import os, subprocess, time, json, urllib.request, shutil

def ollama_up():
    try:
        return json.loads(urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2).read())["version"]
    except Exception:
        return None

if shutil.which("ollama") is None:
    # apt-get update first: Kaggle's package list can be stale (zstd 404), and the Ollama installer needs zstd
    subprocess.run("apt-get update -qq && apt-get install -qq -y zstd pciutils lshw > /dev/null", shell=True, check=True)
    subprocess.run("curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.40.16 sh", shell=True, check=True)
    assert shutil.which("ollama"), "ollama did not install - read the messages above"

if ollama_up() is None:
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0")
    log = open("/kaggle/working/ollama.log", "a")
    server = subprocess.Popen(["ollama", "serve"], stdout=log, stderr=subprocess.STDOUT, env=env)
    for _ in range(30):
        if ollama_up(): break
        time.sleep(1)

print("Ollama server version:", ollama_up() or "NOT RUNNING")
!grep -iE "inference compute" /kaggle/working/ollama.log | tail -1
```

## Cell B — models (same tags as the laptop)

```python
!ollama pull qwen2.5:3b
!ollama pull nomic-embed-text
!ollama list
```

## Cell C — clone, rebuild chunks + embeddings (data/ is not in git)

```python
%cd /kaggle/working
!rm -rf /kaggle/working/localmind && git clone -q https://github.com/ianMuchesia/localmind.git /kaggle/working/localmind
%cd /kaggle/working/localmind/rag-engine
!python -m rag.chunk_stats | head -4
!python -m rag.embed_corpus --strategy recursive
```

## Cell D0 — is Ollama alive? (run before D; if it fails, run Cell A again, then this)

```python
print("server:", ollama_up() or "DEAD - run Cell A again")
r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(
    {"model": "qwen2.5:3b", "stream": False, "messages": [{"role": "user", "content": "say ok"}]}).encode()), timeout=120)
print("chat:", json.loads(r.read())["message"]["content"][:40])
!tail -5 /kaggle/working/ollama.log
```

If Ollama dies again during D, look at the end of the log for the reason:
`!tail -40 /kaggle/working/ollama.log`

## Cell D — the end-to-end exam (requests_e2e.jsonl, 50) with a GPU log

```python
%cd /kaggle/working/localmind/agent-runtime
!python -m evaluation.agent_eval --classify-only --exam evaluation/requests_e2e.jsonl
```

```python
import subprocess, csv
gpu_log = open("/kaggle/working/gpu_log.csv", "w")
mon = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,index,memory.used,utilization.gpu,power.draw,clocks.sm",
                        "--format=csv,noheader", "-l", "1"], stdout=gpu_log)
!python -m evaluation.agent_eval --exam evaluation/requests_e2e.jsonl --label e2e-kaggle-t4
mon.terminate()
rows = [r for r in csv.reader(open("/kaggle/working/gpu_log.csv")) if len(r) == 6 and r[1].strip() == "0"]
print("GPU0 peak memory:", max(int(r[2].split()[0]) for r in rows), "MiB")
print("GPU0 peak util  :", max(int(r[3].split()[0]) for r in rows), "%")
!cd /kaggle/working && zip -qr agent-kaggle-t4.zip localmind/agent-runtime/evaluation/results/agent-* gpu_log.csv && ls -la agent-kaggle-t4.zip
```

Download `agent-kaggle-t4.zip` from the Output panel (the JSON has every answer, for reading by hand), or paste the printed table.

## Optional Cell E — the old exam (31) on GPU, same code, to compare with the CPU baseline

```python
!python -m evaluation.agent_eval --label old-kaggle-t4
```
