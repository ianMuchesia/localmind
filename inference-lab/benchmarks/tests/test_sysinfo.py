"""Parsing Linux /proc text. Tests use sample text, so they also run on Windows."""

import pytest

from localbench.sysinfo import parse_cpuinfo, parse_meminfo, parse_proc_status, process_memory

PROC_STATUS = """Name:\tllama-server
VmPeak:\t 5000000 kB
VmHWM:\t 3465216 kB
VmRSS:\t 3400000 kB
RssAnon:\t 1553326 kB
RssFile:\t 1897974 kB
RssShmem:\t       0 kB
"""


def test_proc_status_kb_to_mib():
    m = parse_proc_status(PROC_STATUS)
    assert m.rss_anon_mib == pytest.approx(1553326 / 1024)
    assert m.rss_file_mib == pytest.approx(1897974 / 1024)
    assert m.peak_rss_mib == pytest.approx(3465216 / 1024)


def test_proc_status_missing_field_raises():
    with pytest.raises(ValueError, match="RssFile"):
        parse_proc_status("RssAnon:\t 1 kB\nVmHWM:\t 2 kB\n")


def test_process_memory_unknown_pid_is_none():
    assert process_memory(None) is None
    assert process_memory(999_999_999) is None  # no such process (or no /proc on Windows)


def test_cpuinfo_keeps_only_interesting_flags():
    text = "model name\t: Intel(R) Core(TM) i7-1185G7\nflags\t\t: fpu avx avx2 fma avx512f sse4_2\n" * 2
    info = parse_cpuinfo(text)
    assert info["cpu_model"] == "Intel(R) Core(TM) i7-1185G7"
    assert info["cpu_flags"] == ["avx", "avx2", "fma", "avx512f"]


def test_meminfo_kb_to_gib():
    text = "MemTotal:       16000000 kB\nMemFree: 1 kB\nMemAvailable:    8388608 kB\nSwapTotal:  0 kB\n"
    info = parse_meminfo(text)
    assert info["MemAvailable_gib"] == 8.0
    assert info["SwapTotal_gib"] == 0.0
    assert "MemFree_gib" not in info


def test_empty_input_degrades_gracefully():
    """On Windows there is no /proc: the snapshot must be blank, not crash."""
    assert parse_cpuinfo("") == {"cpu_model": None, "cpu_flags": []}
    assert parse_meminfo("") == {}
