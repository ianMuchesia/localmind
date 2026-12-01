# localbench — Ollama vs llama.cpp benchmark

Runs the same prompts through Ollama and through llama.cpp (on the **same GGUF file**) and writes JSON + CSV results.
Standard library only (Python 3.11+). Results and findings: [Experiment 001](../../docs/experiments/001-ollama-vs-llamacpp-q4-vs-q8.md).

## Layout

| File | Job |
|---|---|
| `config.toml` | The experiment: models, prompts, settings (shared by all machines) |
| `localbench/config.py` | Loads `config.toml` + machine env vars (`.env.example`) |
| `localbench/engines.py` | Talks to Ollama; starts/stops our own `llama-server` |
| `localbench/metrics.py` | Turns a streamed answer into TTFT, prefill tok/s, decode tok/s |
| `localbench/sysinfo.py` | Hardware, power state, per-process memory (Linux `/proc`) |
| `localbench/report.py` | Medians per engine × quant × prompt; writes JSON/CSV |
| `tests/` | Unit tests — no engines or models needed |

## Run the benchmark

Needs: Ollama running with both models pulled, llama.cpp in `inference-lab/llama-cpp/bin/`. Plug in the charger.

```bash
cd inference-lab/benchmarks
python3 -m localbench --help
python3 -m localbench                     # full matrix
python3 -m localbench --engines ollama --quants Q4_K_M --prompts short --runs 2   # quick check
```

## Run the tests

Linux / Parrot:
```bash
cd inference-lab/benchmarks
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -v
```

Windows (PowerShell):
```powershell
cd inference-lab\benchmarks
python -m venv .venv; .\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -v
```

Expected: `38 passed`.

## Troubleshooting

| Error | Fix |
|---|---|
| `port 8080 is already in use` | stop any `llama-server` you started by hand, or set `LLAMACPP_PORT` |
| `could not find GGUF blob` | `ollama pull <tag>` |
| `llama-server not found` | set `LLAMACPP_BIN_DIR` or extract the release into `inference-lab/llama-cpp/bin/` |
| warning `running on BATTERY` | plug in — battery results are not comparable |
| memory columns empty | expected on Windows (no `/proc`) |
