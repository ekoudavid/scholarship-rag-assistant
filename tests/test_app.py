"""Tests run in mock mode (no API key needed):  pytest -q"""
import os
import sys
from pathlib import Path

os.environ["MOCK_MODE"] = "1"
os.environ["GEMINI_API_KEY"] = ""
os.environ["RATE_LIMIT_PER_MIN"] = "3"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
import app as backend  # noqa: E402

client = TestClient(backend.app)


def ask(text, ip="1.1.1.1"):
    return client.post("/chat", json={"messages": [{"role": "user", "content": text}]},
                       headers={"x-forwarded-for": ip})


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["mock_mode"] is True
    assert r.json()["chunks"] > 10


def test_chunks_keep_section_context():
    assert all(c["text"].startswith("[") for c in backend.CHUNKS)
    assert {"Riverbend Academy", "Hilltop College"} <= {c["section"] for c in backend.CHUNKS}


def test_retrieval_finds_fee_answer():
    top = backend.retrieve("Is there an application fee?", k=3)
    assert any("no application fee" in c["text"].lower() for c in top)


def test_chat_returns_reply_and_sources():
    r = ask("When is the deadline for Hilltop College?", ip="2.2.2.2")
    assert r.status_code == 200
    assert "28 February 2027" in r.json()["reply"]
    assert "Hilltop College" in r.json()["sources"]


def test_last_message_must_be_user():
    r = client.post("/chat", json={"messages": [{"role": "assistant", "content": "hi"}]})
    assert r.status_code == 400


def test_rate_limit():
    codes = [ask("fee", ip="9.9.9.9").status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
