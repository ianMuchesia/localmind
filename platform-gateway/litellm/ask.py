"""Ask our model one question through LiteLLM. LiteLLM must be running (start.cmd)."""
import json
import sys
import urllib.request
from pathlib import Path

key = (Path(__file__).parent / ".env").read_text().strip().split("=", 1)[1]

question = {
    "model": "localmind-chat",                                  # our invented name, not qwen
    "messages": [{"role": "user", "content": sys.argv[1]}],
}
request = urllib.request.Request(
    "http://127.0.0.1:4000/v1/chat/completions",                # LiteLLM, not Ollama
    data=json.dumps(question).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
)
with urllib.request.urlopen(request, timeout=300) as reply:
    answer = json.load(reply)
    who = reply.headers.get("x-litellm-model-api-base")         # which server answered

print(answer["choices"][0]["message"]["content"])
print("\ntokens:", answer["usage"]["prompt_tokens"], "in,", answer["usage"]["completion_tokens"], "out")
print("answered by:", who)