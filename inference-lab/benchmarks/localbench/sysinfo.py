"""Hardware facts and per-process memory, read from Linux /proc.

On non-Linux systems these functions return None/empty values instead of failing,
so the benchmark still runs (memory columns are then blank).
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

PROC = Path("/proc")


@dataclass(frozen=True)
class ProcessMemory:
    """Memory of one process, in MiB.

    rss_anon: memory the process owns (KV cache, compute buffers, repacked/loaded weights).
              Cannot be dropped; with no swap, running out of it means an OOM kill.
    rss_file: file-backed pages (e.g. an mmapped GGUF). Linux can drop and re-read them.
    peak_rss: VmHWM — the highest total RSS the process has reached so far.
    """

    rss_anon_mib: float
    rss_file_mib: float
    peak_rss_mib: float


def parse_proc_status(text: str) -> ProcessMemory:
    """Parse /proc/<pid>/status. Values there are in kB."""
    values: dict[str, int] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if key in ("RssAnon", "RssFile", "VmHWM") and parts:
            values[key] = int(parts[0])
    missing = {"RssAnon", "RssFile", "VmHWM"} - values.keys()
    if missing:
        raise ValueError(f"/proc status is missing fields: {sorted(missing)}")
    return ProcessMemory(
        rss_anon_mib=values["RssAnon"] / 1024,
        rss_file_mib=values["RssFile"] / 1024,
        peak_rss_mib=values["VmHWM"] / 1024,
    )


def process_memory(pid: int | None) -> ProcessMemory | None:
    """Memory of a process, or None if unknown/unreadable.

    /proc/<pid>/status is readable for other users' processes (Ollama's runner runs as the
    'ollama' user), unlike /proc/<pid>/smaps, which needs extra permissions.
    """
    if pid is None:
        return None
    try:
        return parse_proc_status((PROC / str(pid) / "status").read_text())
    except (OSError, ValueError):
        return None


def find_pids_with_arg(fragment: str, exclude: set[int] | None = None) -> list[int]:
    """PIDs whose command line contains `fragment` (e.g. a GGUF blob path)."""
    exclude = exclude or set()
    pids: list[int] = []
    if not PROC.is_dir():
        return pids
    for entry in PROC.iterdir():
        if not entry.name.isdigit() or int(entry.name) in exclude or int(entry.name) == os.getpid():
            continue
        try:
            argv = (entry / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        # argv[0] must be a server binary: skips shells/greps that merely mention the path.
        if argv and argv[0].endswith(b"llama-server") and any(fragment.encode() in a for a in argv):
            pids.append(int(entry.name))
    return pids


def parse_cpuinfo(text: str) -> dict[str, object]:
    model, flags = None, set()
    for line in text.splitlines():
        key, _, value = line.partition(":")
        key = key.strip()
        if key == "model name" and model is None:
            model = value.strip()
        elif key == "flags" and not flags:
            flags = set(value.split())
    interesting = ["avx", "avx2", "fma", "f16c", "avx512f", "avx512_vnni", "avx512_bf16", "amx_tile"]
    return {"cpu_model": model, "cpu_flags": [f for f in interesting if f in flags]}


def parse_meminfo(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        if key in ("MemTotal", "MemAvailable", "SwapTotal") and rest.split():
            out[f"{key}_gib"] = round(int(rest.split()[0]) / 1024 / 1024, 2)
    return out


def _read(path: Path) -> str:
    try:
        return path.read_text()
    except OSError:
        return ""


def hardware_snapshot() -> dict[str, object]:
    """Facts that change results. No hostname/username: results are committed to a public repo."""
    snap: dict[str, object] = {
        "os": platform.system(),
        "kernel": platform.release(),
        "python": platform.python_version(),
        "logical_cpus": os.cpu_count(),
    }
    snap.update(parse_cpuinfo(_read(PROC / "cpuinfo")))
    snap.update(parse_meminfo(_read(PROC / "meminfo")))
    os_release = _read(Path("/etc/os-release"))
    for line in os_release.splitlines():
        if line.startswith("PRETTY_NAME="):
            snap["distro"] = line.split("=", 1)[1].strip('"')
    return snap


def mem_available_gib() -> float | None:
    return parse_meminfo(_read(PROC / "meminfo")).get("MemAvailable_gib")











def _nvidia_smi(query: str) -> str | None:
    """Run an nvidia-smi query; None when there is no NVIDIA driver (laptops, Windows without NVIDIA)."""
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        out = subprocess.run(["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def parse_gpu_memory_used(text: str) -> float:
    """nvidia-smi 'memory.used' output: one MiB value per GPU, one per line. Returns the sum.

    nvidia-smi ignores CUDA_VISIBLE_DEVICES, so with one GPU hidden this sums the used GPU and an
    idle one (~3 MiB) — close enough, and never misses memory on a GPU we didn't expect."""
    return float(sum(float(line.strip()) for line in text.splitlines() if line.strip()))


def gpu_memory_used_mib() -> float | None:
    out = _nvidia_smi("memory.used")
    return parse_gpu_memory_used(out) if out else None


def parse_gpu_inventory(text: str) -> list[dict[str, object]]:
    gpus = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 4:
            gpus.append({"index": int(parts[0]), "name": parts[1], "driver": parts[2],
                         "memory_total_mib": float(parts[3])})
    return gpus


def gpu_snapshot() -> dict[str, object]:
    """GPU facts recorded with every result (empty list = no NVIDIA GPU)."""
    out = _nvidia_smi("index,name,driver_version,memory.total")
    return {"gpus": parse_gpu_inventory(out) if out else [],
            "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES")}


def power_state() -> dict[str, object]:
    """Laptops throttle on battery: the same benchmark can run much slower unplugged.
    Recorded with every result so runs under different power conditions are never mixed."""
    supplies = Path("/sys/class/power_supply")
    on_ac: bool | None = None
    battery: str | None = None
    if supplies.is_dir():
        for s in supplies.iterdir():
            kind = _read(s / "type").strip()
            if kind == "Mains":
                on_ac = _read(s / "online").strip() == "1"
            elif kind == "Battery":
                battery = _read(s / "status").strip() or None
    governor = _read(Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")).strip() or None
    return {"on_ac_power": on_ac, "battery_status": battery, "cpu_governor": governor}