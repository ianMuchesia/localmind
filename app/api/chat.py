"""The chat address, in the OpenAI shape, so LibreChat can call our agent like a model."""
import json
import time
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.services.agent import work
from fastapi import APIRouter, Header, HTTPException

router = APIRouter(prefix="/v1")
MODEL = "localmind-agent"


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str = MODEL
    messages: list[Message]
    stream: bool = False


def event(delta: dict, finish: str | None = None) -> str:
    """One SSE piece, in the OpenAI shape."""
    chunk = {"object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL,
             "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
    return f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"


def sse(request: str, conversation_id: str | None) -> Iterator[str]:
    for kind, text in work(request, conversation_id):
        if kind == "step":
            yield event({"reasoning_content": text})     # a step: "Searching our documents..."
        else:
            yield event({"content": text})               # a line of the answer
    yield event({}, "stop")
    yield "data: [DONE]\n\n"


@router.get("/models")
def models() -> dict:
    return {"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "localmind"}]}


@router.post("/chat/completions")
def chat_completions(body: ChatRequest, x_conversation_id: str | None = Header(None)):
    if not body.messages or body.messages[-1].role != "user":
        raise HTTPException(400, "the last message must come from the user")
    request = body.messages[-1].content
    if body.stream:
        return StreamingResponse(sse(request, x_conversation_id), media_type="text/event-stream")
    answer = "".join(text for kind, text in work(request, x_conversation_id) if kind == "answer")
    return {"object": "chat.completion", "created": int(time.time()), "model": MODEL,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}]}