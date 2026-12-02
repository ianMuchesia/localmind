"""Turn a streamed response into one normalised measurement.

Every engine streams their answer in small pieces. We timestamp every piece ourselves
(client view) and also read the engine's own counters from the final piece (engine view).
Parsing is pure functions over (timestamp, line) pairs, so it is unit-testable without a server.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass


class StreamError(RuntimeError):
    """The engine's stream ended without the data we need."""


@dataclass(frozen=True)
class Measurement:
    # Client view (what a user feels), measured with our own clock
    ttft_ms: float | None  # request sent -> first visible text
    total_ms: float  # request sent -> stream finished
    # Engine view, from the engine's own counters
    prompt_tokens: int | None  # whole prompt after the chat template
    cached_tokens: int | None  # reused from the prefix cache (should be ~0: we defeat it)
    prefill_tokens: int | None  # actually processed = prompt - cached
    prefill_ms: float | None
    gen_tokens: int | None
    decode_ms: float | None
    finish_reason: str | None
    text: str

    @property
    def prefill_tps(self) -> float | None:
        return _rate(self.prefill_tokens, self.prefill_ms)

    @property
    def decode_tps(self) -> float | None:
        return _rate(self.gen_tokens, self.decode_ms)

    @property
    def client_decode_tps(self) -> float | None:
        """Tokens after the first one, divided by the time after the first one (client clock)."""
        if self.ttft_ms is None or self.gen_tokens is None or self.gen_tokens < 2:
            return None
        return _rate(self.gen_tokens - 1, self.total_ms - self.ttft_ms)


def _rate(tokens: int | None, ms: float | None) -> float | None:
    if tokens is None or ms is None or ms <= 0:
        return None
    return tokens / (ms / 1000.0)


TimedLines = Iterable[tuple[float, str]]  # (seconds since request was sent, raw line)


def parse_ollama_stream(lines: TimedLines) -> Measurement:
    """Ollama /api/chat stream: one JSON object per line; the last has done=true + counters (ns)."""
    ttft_s: float | None = None
    end_s = 0.0
    text: list[str] = []
    final: dict | None = None
    for t, line in lines:
        if not line.strip():
            continue
        obj = json.loads(line)
        if "error" in obj:
            raise StreamError(f"ollama error: {obj['error']}")
        end_s = t
        piece = (obj.get("message") or {}).get("content") or ""
        if piece:
            text.append(piece)
            if ttft_s is None:
                ttft_s = t
        if obj.get("done"):
            final = obj
    if final is None:
        raise StreamError("ollama stream ended without a final 'done' message")

    prompt = final.get("prompt_eval_count")
    cached = final.get("prompt_eval_cached_count", 0)
    return Measurement(
        ttft_ms=None if ttft_s is None else ttft_s * 1000,
        total_ms=end_s * 1000,
        prompt_tokens=prompt,  # Ollama reports the TOTAL prompt (cached included)
        cached_tokens=cached,
        prefill_tokens=None if prompt is None else prompt - (cached or 0),
        prefill_ms=_ns_to_ms(final.get("prompt_eval_duration")),
        gen_tokens=final.get("eval_count"),
        decode_ms=_ns_to_ms(final.get("eval_duration")),
        finish_reason=final.get("done_reason"),
        text="".join(text),
    )


def parse_llamacpp_stream(lines: TimedLines) -> Measurement:
    """llama-server /v1/chat/completions SSE stream: 'data: {json}' lines, then 'data: [DONE]'.

    The first chunk only carries the role (no text) — it must not count as the first token.
    The chunk with finish_reason also carries llama.cpp's 'timings'.
    """
    ttft_s: float | None = None
    end_s = 0.0
    text: list[str] = []
    timings: dict | None = None
    finish: str | None = None
    for t, line in lines:
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        end_s = t
        if payload == "[DONE]":
            break
        obj = json.loads(payload)
        if "error" in obj:
            raise StreamError(f"llama.cpp error: {obj['error']}")
        for choice in obj.get("choices", []):
            piece = (choice.get("delta") or {}).get("content") or ""
            if piece:
                text.append(piece)
                if ttft_s is None:
                    ttft_s = t
            finish = choice.get("finish_reason") or finish
        if "timings" in obj:
            timings = obj["timings"]
    if timings is None:
        raise StreamError("llama.cpp stream ended without 'timings'")

    processed = timings.get("prompt_n")
    cached = timings.get("cache_n", 0)
    return Measurement(
        ttft_ms=None if ttft_s is None else ttft_s * 1000,
        total_ms=end_s * 1000,
        prompt_tokens=None if processed is None else processed + (cached or 0),  # llama.cpp reports PROCESSED
        cached_tokens=cached,
        prefill_tokens=processed,
        prefill_ms=timings.get("prompt_ms"),
        gen_tokens=timings.get("predicted_n"),
        decode_ms=timings.get("predicted_ms"),
        finish_reason=finish,
        text="".join(text),
    )


def parse_openai_stream(lines: TimedLines) -> Measurement:
    """Generic OpenAI-compatible SSE stream (vLLM). Request it with stream_options.include_usage.

    Unlike llama.cpp, vLLM sends no engine timings: only token COUNTS (final 'usage' chunk).
    So prefill_ms / decode_ms stay None and speed comes from our own clock:
    TTFT for prefill, client_decode_tps for decode.
    """
    ttft_s: float | None = None
    end_s = 0.0
    text: list[str] = []
    usage: dict | None = None
    finish: str | None = None
    for t, line in lines:
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        end_s = t
        if payload == "[DONE]":
            break
        obj = json.loads(payload)
        if "error" in obj:
            raise StreamError(f"server error: {obj['error']}")
        for choice in obj.get("choices") or []:
            piece = (choice.get("delta") or {}).get("content") or ""
            if piece:
                text.append(piece)
                if ttft_s is None:
                    ttft_s = t
            finish = choice.get("finish_reason") or finish
        if obj.get("usage"):
            usage = obj["usage"]
    if usage is None:
        raise StreamError("stream ended without 'usage' (send stream_options.include_usage=true)")

    prompt = usage.get("prompt_tokens")
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    return Measurement(
        ttft_ms=None if ttft_s is None else ttft_s * 1000,
        total_ms=end_s * 1000,
        prompt_tokens=prompt,
        cached_tokens=cached,
        prefill_tokens=None if prompt is None else prompt - cached,
        prefill_ms=None,  # not reported by the engine
        gen_tokens=usage.get("completion_tokens"),
        decode_ms=None,  # not reported by the engine -> use client_decode_tps
        finish_reason=finish,
        text="".join(text),
    )


def _ns_to_ms(ns: int | None) -> float | None:
    return None if ns is None else ns / 1_000_000