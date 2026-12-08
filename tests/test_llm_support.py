"""Offline tests for OLLAMA_BASE_URL handling in gridworld.llm_support."""
from io import BytesIO
import json

import pytest

from gridworld import llm_support


def _fake_response(content: dict) -> BytesIO:
    envelope = {"done": True, "message": {"content": json.dumps(content)}}
    return BytesIO(json.dumps(envelope).encode("utf-8"))


@pytest.mark.parametrize(
    ("env_value", "expected_url"),
    [
        (None, "http://127.0.0.1:11434/api/chat"),
        ("", "http://127.0.0.1:11434/api/chat"),
        ("   ", "http://127.0.0.1:11434/api/chat"),
        ("http://127.0.0.1:11435", "http://127.0.0.1:11435/api/chat"),
        ("http://127.0.0.1:11435/", "http://127.0.0.1:11435/api/chat"),
        ("http://127.0.0.1:11435///", "http://127.0.0.1:11435/api/chat"),
        ("http://ollama:11434", "http://ollama:11434/api/chat"),
        ("http://ollama:11434/", "http://ollama:11434/api/chat"),
        ("http://127.0.0.1:11435/api/chat", "http://127.0.0.1:11435/api/chat"),
        ("http://127.0.0.1:11435/api/chat/", "http://127.0.0.1:11435/api/chat"),
    ],
)
def test_llm_json_builds_expected_chat_url(monkeypatch, env_value, expected_url):
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["request"] = request
        captured["timeout"] = timeout
        return _fake_response(
            {"question": "What keeps food cold?", "expected_answer": "a fridge"}
        )

    if env_value is None:
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    else:
        monkeypatch.setenv("OLLAMA_BASE_URL", env_value)
    monkeypatch.setattr(llm_support, "urlopen", fake_urlopen)

    result = llm_support.llm_json(
        llm_support.GENERATION_PROMPT, {"topic": "kitchen"}, "riddle"
    )

    assert result == {"question": "What keeps food cold?", "expected_answer": "a fridge"}
    assert captured["request"].full_url == expected_url
    body = json.loads(captured["request"].data)
    assert body["model"] == "qwen2.5:1.5b-instruct-q4_K_M"
    assert body["options"]["num_gpu"] == 0