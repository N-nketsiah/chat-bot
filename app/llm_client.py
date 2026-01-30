import os
from groq import Groq
from typing import List, Dict

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

SYSTEM_PROMPT = "You are a helpful AI assistant."


def create_chat_completion(input_messages: List[Dict]) -> str:
    """
    Non-streaming chat completion using Groq
    """
    messages = _normalize_messages(input_messages)

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.7,
        max_tokens=512,
    )

    return completion.choices[0].message.content or ""


def stream_chat_completion(input_messages: List[Dict]):
    """
    Streaming chat completion using Groq
    """
    messages = _normalize_messages(input_messages)

    stream = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.7,
        max_tokens=512,
        stream=True,
    )

    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


def _normalize_messages(input_messages: List[Dict]) -> List[Dict]:
    """
    Ensures messages are in Groq-compatible format
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    for msg in input_messages:
        role = msg.get("role", "user")
        if role not in ("system", "assistant", "user"):
            role = "user"
        messages.append(
            {
                "role": role,
                "content": msg.get("content", ""),
            }
        )

    return messages
