import json
import requests
from app.settings import settings
from app.openai_client import get_client


def _ollama_messages(input_messages: list) -> list:
    messages = []
    for msg in input_messages:
        role = msg.get("role")
        if role == "system":
            role = "system"
        elif role == "assistant":
            role = "assistant"
        else:
            role = "user"
        messages.append({"role": role, "content": msg.get("content", "")})
    return messages


def create_chat_completion(input_messages: list) -> str:
    if settings.llm_provider == "ollama":
        payload = {
            "model": settings.ollama_model,
            "messages": _ollama_messages(input_messages),
            "stream": False,
        }
        resp = requests.post(f"{settings.ollama_url}/api/chat", json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "")

    client = get_client()
    if hasattr(client, "responses"):
        response = client.responses.create(model=settings.openai_model, input=input_messages)
        return response.output_text or ""

    response = client.chat.completions.create(model=settings.openai_model, messages=input_messages)
    return response.choices[0].message.content or ""


def stream_chat_completion(input_messages: list):
    if settings.llm_provider == "ollama":
        payload = {
            "model": settings.ollama_model,
            "messages": _ollama_messages(input_messages),
            "stream": True,
        }
        with requests.post(
            f"{settings.ollama_url}/api/chat", json=payload, stream=True, timeout=300
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line:
                    continue
                data = line.decode("utf-8")
                try:
                    chunk = json.loads(data)
                except Exception:
                    continue
                if chunk.get("done"):
                    break
                delta = chunk.get("message", {}).get("content")
                if delta:
                    yield delta
        return

    client = get_client()
    if hasattr(client, "responses"):
        stream = client.responses.create(model=settings.openai_model, input=input_messages, stream=True)
        for event in stream:
            if event.type == "response.output_text.delta":
                yield event.delta or ""
            elif event.type == "response.completed":
                break
        return

    stream = client.chat.completions.create(model=settings.openai_model, messages=input_messages, stream=True)
    for event in stream:
        delta = event.choices[0].delta.content if event.choices else None
        if delta:
            yield delta
