"""Stream parsing: the heart of the benchmark. If this is wrong, every number is wrong.

Each test feeds a fake stream of (seconds since request, raw line) — no engine needed.
The fake streams copy the real shapes both engines send.
"""

import json

import pytest

from localbench.metrics import (
    Measurement, StreamError, parse_llamacpp_stream, parse_ollama_stream, parse_openai_stream)


# ---------------------------------------------------------------- Ollama


def _ollama_stream() -> list[tuple[float, str]]:
    chunks = [
        (0.95, {"message": {"role": "assistant", "content": ""}, "done": False}),  # empty piece: not a token
        (1.00, {"message": {"role": "assistant", "content": "A payment"}, "done": False}),
        (1.10, {"message": {"role": "assistant", "content": " callback"}, "done": False}),
        (
            2.00,
            {
                "message": {"role": "assistant", "content": ""},
                "done": True,
                "done_reason": "length",
                "prompt_eval_count": 67,  # Ollama: TOTAL prompt, cached included
                "prompt_eval_cached_count": 5,
                "prompt_eval_duration": 1_000_000_000,  # nanoseconds -> 1000 ms
                "eval_count": 11,
                "eval_duration": 1_000_000_000,
            },
        ),
    ]
    return [(t, json.dumps(obj)) for t, obj in chunks]


def test_ollama_ttft_is_first_visible_text_not_first_line():
    m = parse_ollama_stream(_ollama_stream())
    assert m.ttft_ms == pytest.approx(1000.0)  # the 0.95 s line had no text
    assert m.total_ms == pytest.approx(2000.0)
    assert m.text == "A payment callback"


def test_ollama_counters_and_units():
    m = parse_ollama_stream(_ollama_stream())
    assert m.prompt_tokens == 67
    assert m.cached_tokens == 5
    assert m.prefill_tokens == 62  # 67 total - 5 cached = actually processed
    assert m.prefill_ms == pytest.approx(1000.0)  # ns converted to ms
    assert m.prefill_tps == pytest.approx(62.0)
    assert m.decode_tps == pytest.approx(11.0)
    assert m.finish_reason == "length"


def test_ollama_blank_lines_are_ignored():
    lines = [(0.1, ""), (0.2, "   ")] + _ollama_stream()
    assert parse_ollama_stream(lines).gen_tokens == 11


def test_ollama_error_object_raises():
    with pytest.raises(StreamError, match="model not found"):
        parse_ollama_stream([(0.1, json.dumps({"error": "model not found"}))])


def test_ollama_stream_without_done_raises():
    with pytest.raises(StreamError, match="done"):
        parse_ollama_stream(_ollama_stream()[:-1])


# ---------------------------------------------------------------- llama.cpp


def _sse(obj: dict | str) -> str:
    return "data: " + (obj if isinstance(obj, str) else json.dumps(obj))


def _llamacpp_stream() -> list[tuple[float, str]]:
    return [
        (0.50, _sse({"choices": [{"delta": {"role": "assistant"}, "finish_reason": None}]})),  # role only
        (0.60, ""),  # SSE blank separator
        (1.00, _sse({"choices": [{"delta": {"content": "A payment"}, "finish_reason": None}]})),
        (1.10, _sse({"choices": [{"delta": {"content": " callback"}, "finish_reason": None}]})),
        (
            2.00,
            _sse(
                {
                    "choices": [{"delta": {}, "finish_reason": "length"}],
                    "timings": {
                        "prompt_n": 61,  # llama.cpp: PROCESSED only (cache excluded)
                        "cache_n": 5,
                        "prompt_ms": 1000.0,
                        "predicted_n": 11,
                        "predicted_ms": 1000.0,
                    },
                }
            ),
        ),
        (2.01, _sse("[DONE]")),
    ]


def test_llamacpp_role_only_chunk_is_not_first_token():
    m = parse_llamacpp_stream(_llamacpp_stream())
    assert m.ttft_ms == pytest.approx(1000.0)  # NOT 500: the first chunk carried no text
    assert m.text == "A payment callback"


def test_llamacpp_prompt_total_is_processed_plus_cached():
    """The two engines count the prompt differently; we normalise to the same meaning."""
    m = parse_llamacpp_stream(_llamacpp_stream())
    assert m.prefill_tokens == 61
    assert m.cached_tokens == 5
    assert m.prompt_tokens == 66
    assert m.prefill_tps == pytest.approx(61.0)
    assert m.decode_tps == pytest.approx(11.0)
    assert m.finish_reason == "length"


def test_llamacpp_stops_at_done_marker():
    lines = _llamacpp_stream() + [(9.0, _sse({"choices": [{"delta": {"content": "ignored"}}]}))]
    m = parse_llamacpp_stream(lines)
    assert m.total_ms == pytest.approx(2010.0)
    assert "ignored" not in m.text


def test_llamacpp_without_timings_raises():
    lines = [line for line in _llamacpp_stream() if "timings" not in line[1]]
    with pytest.raises(StreamError, match="timings"):
        parse_llamacpp_stream(lines)


def test_llamacpp_error_object_raises():
    with pytest.raises(StreamError, match="context"):
        parse_llamacpp_stream([(0.1, _sse({"error": {"message": "context too long"}}))])


# ---------------------------------------------------------------- derived rates


def _m(**kw) -> Measurement:
    base = dict(ttft_ms=1000.0, total_ms=2000.0, prompt_tokens=10, cached_tokens=0, prefill_tokens=10,
                prefill_ms=500.0, gen_tokens=11, decode_ms=1000.0, finish_reason="stop", text="x")
    base.update(kw)
    return Measurement(**base)


def test_client_decode_rate_excludes_first_token():
    # 10 tokens after the first one, in the 1000 ms after the first one
    assert _m().client_decode_tps == pytest.approx(10.0)


@pytest.mark.parametrize("kw", [{"decode_ms": 0}, {"decode_ms": None}, {"gen_tokens": None}])
def test_rates_are_none_instead_of_crashing(kw):
    assert _m(**kw).decode_tps is None


def test_client_decode_rate_needs_two_tokens():
    assert _m(gen_tokens=1).client_decode_tps is None
    assert _m(ttft_ms=None).client_decode_tps is None


# ---------------------------------------------------------------- OpenAI-compatible (vLLM)


def _openai_stream(usage: bool = True) -> list[tuple[float, str]]:
    chunks = [
        (0.30, {"choices": [{"delta": {"role": "assistant", "content": ""}, "finish_reason": None}]}),
        (0.40, {"choices": [{"delta": {"content": "A payment"}, "finish_reason": None}]}),
        (1.40, {"choices": [{"delta": {"content": " callback"}, "finish_reason": "length"}]}),
    ]
    if usage:  # final chunk: empty choices + token counts
        chunks.append((1.41, {"choices": [], "usage": {"prompt_tokens": 66, "completion_tokens": 11,
                                                       "prompt_tokens_details": {"cached_tokens": 0}}}))
    lines = [(t, "data: " + json.dumps(o)) for t, o in chunks]
    return lines + [(1.42, ""), (1.42, "data: [DONE]")]


def test_openai_counts_and_client_timing():
    m = parse_openai_stream(_openai_stream())
    assert m.ttft_ms == pytest.approx(400.0)  # role-only chunk is not the first token
    assert m.prompt_tokens == 66 and m.prefill_tokens == 66 and m.cached_tokens == 0
    assert m.gen_tokens == 11
    assert m.decode_tps is None  # vLLM sends no engine timings
    # 10 tokens after the first one, over 1.42 - 0.40 s
    assert m.client_decode_tps == pytest.approx(10 / 1.02)
    assert m.finish_reason == "length"
    assert m.text == "A payment callback"


def test_openai_without_usage_raises():
    with pytest.raises(StreamError):
        parse_openai_stream(_openai_stream(usage=False))


def test_openai_error_object_raises():
    with pytest.raises(StreamError):
        parse_openai_stream([(0.1, 'data: {"error": {"message": "boom"}}')])
