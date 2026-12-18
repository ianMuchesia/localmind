# Kaggle cells — block 4.9 (three engines, 60 new requests)

Platform: Kaggle notebook, **Accelerator: GPU T4 x2**, **Internet: On**. Run the cells in order.
Only GPU 0 is used. Nothing here runs on the work laptop (Hermes installs many programs and can run commands).

Same model for all three engines: `qwen3:4b-instruct` (no "thinking" mode). Hermes needs a 64,000-token window,
so it gets the same model under another name with a bigger window (`qwen3-4b-instruct-64k`, Cell B).

Order: ours → langgraph → hermes. The two first ones share the 4,096 window; Hermes last, because its 64k model
takes most of the GPU memory.

## Cell A — install (pinned) + start Ollama on GPU 0 (safe to re-run)

```python
import os, subprocess, time, json, urllib.request, shutil

def ollama_up():
    try:
        return json.loads(urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2).read())["version"]
    except Exception:
        return None

if shutil.which("ollama") is None:
    subprocess.run("apt-get update -qq && apt-get install -qq -y zstd pciutils lshw > /dev/null", shell=True, check=True)
    subprocess.run("curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION=0.40.16 sh", shell=True, check=True)
    assert shutil.which("ollama"), "ollama did not install - read the messages above"

if ollama_up() is None:
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", OLLAMA_NUM_PARALLEL="1")
    log = open("/kaggle/working/ollama.log", "a")
    server = subprocess.Popen(["ollama", "serve"], stdout=log, stderr=subprocess.STDOUT, env=env)
    for _ in range(30):
        if ollama_up(): break
        time.sleep(1)

print("Ollama server version:", ollama_up() or "NOT RUNNING")
```

## Cell B — models: the same weights, two windows

```python
!ollama pull qwen3:4b-instruct
!ollama pull nomic-embed-text
open("/kaggle/working/Modelfile", "w").write("FROM qwen3:4b-instruct\nPARAMETER num_ctx 64000\nPARAMETER temperature 0\n")
!ollama create qwen3-4b-instruct-64k -f /kaggle/working/Modelfile
!ollama list
!ollama show qwen3:4b-instruct | head -12
```

## Cell C — clone (check the commit), rebuild chunks + embeddings, LangGraph pinned

```python
%cd /kaggle/working
!rm -rf /kaggle/working/localmind && git clone -q https://github.com/ianMuchesia/localmind.git /kaggle/working/localmind
%cd /kaggle/working/localmind
!git log --oneline -1
%cd /kaggle/working/localmind/rag-engine
!python -m rag.chunk_stats | head -4
!python -m rag.embed_corpus --strategy recursive
!pip install -q langgraph==1.2.18 langgraph-checkpoint==4.3.2 langgraph-prebuilt==1.1.3 langgraph-sdk==0.4.14 langchain-core==1.7.1
os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LLM_MODEL"] = "qwen3:4b-instruct"
```

Paste me the `git log` line: it must be the commit I name in chat.

## Cell D — our engine, then LangGraph (60 each, ~10 min each is a guess)

```python
%cd /kaggle/working/localmind/agent-runtime
!python -m evaluation.compare_eval ours
!python -m evaluation.compare_eval langgraph
!python -m evaluation.compare_eval --report
```

If it stops (Ollama died), run Cell A again, then the same line: finished requests are skipped.

## Cell E — install Hermes v1.0.6 (pinned to its commit), no browser, no background service

```python
!curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/v1.0.6/scripts/install.sh -o /kaggle/working/hermes-install.sh
!sha256sum /kaggle/working/hermes-install.sh
!bash /kaggle/working/hermes-install.sh --commit bfc3c81caa2837c53baa6930c3c9a458b1c0acc0 --non-interactive --skip-browser --skip-computer-use --no-gateway-service 2>&1 | tail -15
os.environ["PATH"] = os.path.expanduser("~/.local/bin") + ":" + os.environ["PATH"]
!hermes --version
```

The sha256 must be `834210f073bf44b46d7831cb909287a5582de9dcad322c76e8fd7a70339faa39` (the file I read). If not, stop.

## Cell F — Hermes on 2 requests first (smoke test), then read the steps

```python
os.environ["HERMES_WORK"] = "/kaggle/working/hermes-work"
!python -m evaluation.compare_eval hermes --ids a01,c01 --label smoke
!head -c 3000 evaluation/results/compare/hermes-*-smoke.jsonl
```

Paste me the output. If Hermes refuses to start, the reason is in `stderr` in that file. One Kaggle session only:
if it does not work here, we write down why and go on.

## Cell G — Hermes on all 60, then 6 requests again (same steps twice?), then the zip

```python
import csv
gpu_log = open("/kaggle/working/gpu_log.csv", "w")
mon = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,index,memory.used,utilization.gpu",
                        "--format=csv,noheader", "-l", "2"], stdout=gpu_log)
!python -m evaluation.compare_eval hermes
AGAIN = "a03,a12,b02,b15,c05,d04"
!python -m evaluation.compare_eval ours --ids {AGAIN} --label again
!python -m evaluation.compare_eval hermes --ids {AGAIN} --label again
mon.terminate()
rows = [r for r in csv.reader(open("/kaggle/working/gpu_log.csv")) if len(r) == 4 and r[1].strip() == "0"]
print("GPU0 peak memory:", max(int(r[2].split()[0]) for r in rows), "MiB")
!python -m evaluation.compare_eval --report
!cd /kaggle/working && zip -qr compare-t4.zip localmind/agent-runtime/evaluation/results/compare gpu_log.csv && ls -la compare-t4.zip
```

Download `compare-t4.zip` from the Output panel and put it in Downloads. Paste me the `--report` table.
