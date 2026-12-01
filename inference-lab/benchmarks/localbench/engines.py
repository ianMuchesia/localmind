"""The two inference engines under test.

Ollama: already running as a system service; we ask it to load/unload models over its API.
llama.cpp: we start our own llama-server process per model and stop it afterwards, so we
control every flag and know exactly which process to measure.

Only one engine holds a model in RAM at any time: they would otherwise compete for memory
bandwidth (decode is memory-bound) and distort each other's numbers.
"""

from __future__ import annotations

import json
import logging
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from .config import RunSettings
from .metrics import Measurement, parse_llamacpp_stream, parse_ollama_stream
from .sysinfo import find_pids_with_arg

log = logging.getLogger(__name__)


class EngineError(RuntimeError):
    """An engine is unreachable, misconfigured or returned an error."""


# ---------------------------------------------------------------- HTTP helpers

def _post_json(url: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read() or b"{}")
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EngineError(f"POST {url} failed: {exc}") from exc


def _get_json(url: str, timeout: float = 5) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EngineError(f"GET {url} failed: {exc}") from exc


def _stream_lines(url: str, body: dict, timeout: float) -> Iterator[tuple[float, str]]:
    """POST and yield (seconds since the request was sent, line) as each line arrives."""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                yield time.perf_counter() - start, raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise EngineError(f"POST {url} -> HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise EngineError(f"POST {url} failed: {exc}") from exc


def port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def build_messages(system_prompt: str, user_prompt: str, nonce: str) -> list[dict[str, str]]:
    """The nonce goes FIRST in the system message, so the prompt differs from every earlier
    request right after the template's opening tokens -> the prefix cache cannot be reused.
    Both engines get identical messages."""
    system = f"Request {nonce}.\n{system_prompt}".strip()
    return [{"role": "system", "content": system}, {"role": "user", "content": user_prompt}]


# ---------------------------------------------------------------- Ollama

def blob_from_modelfile(modelfile: str) -> Path | None:
    """The 'FROM <path>' line of `ollama show --modelfile`, if it points at a stored blob.
    Works for Linux (/…/blobs/sha256-…) and Windows (C:\\…\\blobs\\sha256-…) paths."""
    for line in modelfile.splitlines():
        if line.startswith("FROM "):
            path = line[5:].strip()
            if "/blobs/" in path or "\\blobs\\" in path:
                return Path(path)
    return None


class Ollama:
    name = "ollama"

    def __init__(self, base_url: str, settings: RunSettings) -> None:
        self.base_url = base_url
        self.s = settings

    def version(self) -> str:
        return str(_get_json(f"{self.base_url}/api/version").get("version"))

    def blob_path(self, tag: str) -> Path:
        """The GGUF file Ollama stored for a tag (its name is the file's sha256)."""
        info = _post_json(f"{self.base_url}/api/show", {"model": tag}, timeout=30)
        blob = blob_from_modelfile(str(info.get("modelfile", "")))
        if blob is None:
            raise EngineError(f"could not find GGUF blob for '{tag}' (is it pulled? `ollama pull {tag}`)")
        return blob

    def model_details(self, tag: str) -> dict:
        return dict(_post_json(f"{self.base_url}/api/show", {"model": tag}, timeout=30).get("details", {}))

    def loaded_models(self) -> list[dict]:
        return list(_get_json(f"{self.base_url}/api/ps").get("models", []))

    def unload_all(self) -> None:
        for m in self.loaded_models():
            log.info("unloading ollama model %s", m["name"])
            _post_json(f"{self.base_url}/api/generate", {"model": m["name"], "keep_alive": 0}, timeout=60)

    def runner_pid(self, blob: Path) -> int | None:
        """Ollama 0.40.x runs each model in its own bundled llama-server process."""
        pids = find_pids_with_arg(str(blob))
        return pids[0] if pids else None

    def chat(self, tag: str, messages: list[dict[str, str]]) -> Measurement:
        body = {
            "model": tag,
            "messages": messages,
            "stream": True,
            "keep_alive": "10m",
            "options": {
                "num_predict": self.s.max_tokens,
                "temperature": self.s.temperature,
                "seed": self.s.seed,
                "num_ctx": self.s.ctx_size,
                "num_thread": self.s.threads,
                "num_batch": self.s.batch_size,
            },
        }
        return parse_ollama_stream(_stream_lines(f"{self.base_url}/api/chat", body, self.s.timeout_s))


# ---------------------------------------------------------------- llama.cpp

def find_llama_server(bin_dir: Path) -> Path:
    """Locate the llama-server binary anywhere under bin_dir (release archives nest it)."""
    for name in ("llama-server", "llama-server.exe"):
        hits = sorted(bin_dir.rglob(name))
        if hits:
            return hits[0]
    raise EngineError(f"llama-server not found under {bin_dir} (set LLAMACPP_BIN_DIR)")


class LlamaCppServer:
    """Starts llama-server for one model; use as a context manager so it is always stopped."""

    name = "llamacpp"

    def __init__(self, binary: Path, model: Path, settings: RunSettings, log_path: Path) -> None:
        self.binary = binary
        self.model = model
        self.s = settings
        self.log_path = log_path
        self.base_url = f"http://127.0.0.1:{settings.llamacpp_port}"
        self.proc: subprocess.Popen[bytes] | None = None
        self.startup_ms: float | None = None

    def command(self) -> list[str]:
        s = self.s
        gpu = [] if s.n_gpu_layers is None else ["--n-gpu-layers", str(s.n_gpu_layers)]
        return [
            str(self.binary),
            "--model", str(self.model),
            "--host", "127.0.0.1",
            "--port", str(s.llamacpp_port),
            "--ctx-size", str(s.ctx_size),
            "--parallel", "1",  # one slot, like Ollama's runner (-np 1): the whole KV cache for one request
            "--threads", str(s.threads),
            "--batch-size", str(s.batch_size),
            "--ubatch-size", str(s.ubatch_size),
            "--log-verbosity", "4",  # prints the memory breakdown (model/context/compute) into the log
            *gpu,
        ]

    def __enter__(self) -> LlamaCppServer:
        if port_in_use(self.s.llamacpp_port):
            raise EngineError(
                f"port {self.s.llamacpp_port} is already in use — stop any llama-server you started by hand"
            )
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        log.info("starting llama-server: %s", " ".join(self.command()))
        start = time.perf_counter()
        logf = self.log_path.open("wb")
        self.proc = subprocess.Popen(self.command(), stdout=logf, stderr=subprocess.STDOUT)
        logf.close()  # the child keeps its own handle
        try:
            self._wait_ready(start)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def _wait_ready(self, start: float, limit_s: float = 180) -> None:
        assert self.proc is not None
        while time.perf_counter() - start < limit_s:
            if self.proc.poll() is not None:
                raise EngineError(f"llama-server exited with code {self.proc.returncode}; see {self.log_path}")
            try:
                if _get_json(f"{self.base_url}/health", timeout=2).get("status") == "ok":
                    self.startup_ms = (time.perf_counter() - start) * 1000
                    return
            except EngineError:
                pass  # still loading
            time.sleep(0.2)
        raise EngineError(f"llama-server not ready after {limit_s}s; see {self.log_path}")

    def __exit__(self, *exc: object) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc = None

    @property
    def pid(self) -> int | None:
        return self.proc.pid if self.proc else None

    def version(self) -> str:
        return str(_get_json(f"{self.base_url}/props").get("build_info"))

    def chat(self, messages: list[dict[str, str]]) -> Measurement:
        body = {
            "messages": messages,
            "stream": True,
            "max_tokens": self.s.max_tokens,
            "temperature": self.s.temperature,
            "seed": self.s.seed,
        }
        return parse_llamacpp_stream(
            _stream_lines(f"{self.base_url}/v1/chat/completions", body, self.s.timeout_s)
        )