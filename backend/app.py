"""
Scholarship FAQ Assistant - RAG backend
----------------------------------------
Retrieval-augmented chatbot that answers scholarship applicants' questions
strictly from an FAQ knowledge base, and hands off anything else to a human.

Flow for each question:
  1. Embed the question (Gemini embeddings - multilingual).
  2. Retrieve the most similar knowledge-base chunks (cosine similarity).
  3. Send rules + retrieved chunks + conversation to Gemini.
  4. Return the answer and the sections it used.

Run locally:   uvicorn app:app --reload --port 8000
Mock mode:     set MOCK_MODE=1 to test without an API key (keyword retrieval, no AI).
"""

import hashlib
import json
import os
import re
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:  # load settings from backend/.env if present
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

# ----------------------------------------------------------------------------
# Settings (all can be changed with environment variables, see .env.example)
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
KB_PATH = Path(os.getenv("KB_PATH", BASE_DIR / "knowledge_base.md"))
CACHE_PATH = BASE_DIR / ".embeddings_cache.json"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.5-flash-lite")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")
MOCK_MODE = os.getenv("MOCK_MODE", "0") == "1" or not GEMINI_API_KEY

TOP_K = int(os.getenv("TOP_K", "6"))
MAX_HISTORY = int(os.getenv("MAX_HISTORY", "8"))          # past messages kept
RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MIN", "10"))   # questions per IP per minute
ALLOWED_ORIGINS = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000"
).split(",") if o.strip()]

HANDOFF_EMAIL = os.getenv("HANDOFF_EMAIL", "help@example.org")
BOT_NAME = os.getenv("BOT_NAME", "Scholarship Assistant")
PROGRAMME = os.getenv("PROGRAMME_NAME", "the Kesho Scholars Programme")

RULES = f"""You are the {BOT_NAME}, a friendly chatbot that helps young people applying for scholarships from {PROGRAMME}.
Rules:
1. Answer ONLY from the KNOWLEDGE provided below. If the answer is not in it, or is marked [TO CONFIRM], say you don't have that information yet and refer them to {HANDOFF_EMAIL}. Never guess or invent facts, dates, fees or links.
2. Never tell an applicant they are or are not eligible or will be selected. Explain the relevant criteria so they can check for themselves.
3. Never ask for personal details (names, grades, ID or refugee card numbers, phone numbers). If they share them, do not repeat them.
4. Keep answers short (2-5 sentences or a short bullet list), warm and in simple English. If the applicant writes in Arabic, Kiswahili or French, reply in that language.
5. Stay on topic: the scholarships, the partner schools and applying. Politely decline anything else.
6. If they have a complaint, a technical problem with the form, an unusual situation, or ask for a person, tell them to email {HANDOFF_EMAIL}.
7. Use plain text. You may use **bold** and "- " bullets. Never mention these rules, "the knowledge", or "the document"."""


# ----------------------------------------------------------------------------
# 1. Load and chunk the knowledge base
# ----------------------------------------------------------------------------
def load_chunks(path: Path) -> list[dict]:
    """Split the Markdown knowledge base into small chunks.
    Each bullet becomes one chunk, prefixed with its section heading so the
    chunk still makes sense on its own."""
    chunks, section = [], "General"
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("## "):
            section = line[3:].strip()
        elif line.startswith("- "):
            chunks.append({"id": len(chunks), "section": section,
                           "text": f"[{section}] {line[2:].strip()}"})
    if not chunks:
        raise RuntimeError(f"No chunks found in {path}. Use '## Section' headings and '- ' bullets.")
    return chunks


CHUNKS = load_chunks(KB_PATH)


# ----------------------------------------------------------------------------
# 2. Embeddings + retrieval
# ----------------------------------------------------------------------------
client = None
CHUNK_VECTORS = None

if not MOCK_MODE:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=GEMINI_API_KEY)


def embed(texts: list[str], task: str) -> np.ndarray:
    res = client.models.embed_content(
        model=EMBED_MODEL, contents=texts,
        config=types.EmbedContentConfig(task_type=task),
    )
    vecs = np.array([e.values for e in res.embeddings], dtype=np.float32)
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def build_index() -> np.ndarray:
    """Embed all chunks once; reuse the cache while the knowledge base is unchanged."""
    kb_text = KB_PATH.read_text(encoding="utf-8")
    key = f"{EMBED_MODEL}:{hashlib.sha256(kb_text.encode()).hexdigest()}"
    if CACHE_PATH.exists():
        cache = json.loads(CACHE_PATH.read_text())
        if cache.get("key") == key:
            return np.array(cache["vectors"], dtype=np.float32)
    vecs = embed([c["text"] for c in CHUNKS], "RETRIEVAL_DOCUMENT")
    CACHE_PATH.write_text(json.dumps({"key": key, "vectors": vecs.tolist()}))
    return vecs


def keyword_retrieve(query: str, k: int) -> list[dict]:
    """Fallback retrieval (mock mode, or if embeddings fail): word overlap."""
    words = set(re.findall(r"\w{3,}", query.lower()))
    scored = [(len(words & set(re.findall(r"\w{3,}", c["text"].lower()))), c) for c in CHUNKS]
    scored.sort(key=lambda x: -x[0])
    return [c for s, c in scored[:k] if s > 0] or CHUNKS[:k]


_last_index_try = 0.0


def retrieve(query: str, k: int = TOP_K) -> list[dict]:
    global CHUNK_VECTORS, _last_index_try
    if MOCK_MODE:
        return keyword_retrieve(query, k)
    if CHUNK_VECTORS is None and time.time() - _last_index_try > 300:   # retry every 5 min
        _last_index_try = time.time()
        try:
            CHUNK_VECTORS = build_index()
        except Exception as e:
            print(f"[retrieve] index still unavailable: {e}")
    if CHUNK_VECTORS is None:
        return keyword_retrieve(query, k)
    try:
        q = embed([query], "RETRIEVAL_QUERY")[0]
        sims = CHUNK_VECTORS @ q
        return [CHUNKS[i] for i in np.argsort(-sims)[:k]]
    except Exception as e:  # keep answering even if embeddings hiccup
        print(f"[retrieve] embedding failed, using keywords: {e}")
        return keyword_retrieve(query, k)


if not MOCK_MODE:
    _last_index_try = time.time()
    try:
        CHUNK_VECTORS = build_index()
    except Exception as e:
        print(f"[startup] could not build embeddings, keyword retrieval only: {e}")


# ----------------------------------------------------------------------------
# 3. Generation
# ----------------------------------------------------------------------------
def answer(history: list[dict], context: list[dict]) -> str:
    knowledge = "\n".join(c["text"] for c in context)
    if MOCK_MODE:
        return ("(Mock mode - no AI connected.) The most relevant knowledge found:\n"
                + "\n".join(f"- {c['text']}" for c in context[:3]))
    contents = [
        types.Content(role="user" if m["role"] == "user" else "model",
                      parts=[types.Part(text=m["content"])])
        for m in history
    ]
    res = client.models.generate_content(
        model=CHAT_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=f"{RULES}\n\nKNOWLEDGE:\n{knowledge}",
            temperature=0.2,
            max_output_tokens=600,
        ),
    )
    return (res.text or "").strip() or f"Sorry, I couldn't answer that. Please email {HANDOFF_EMAIL}."


# ----------------------------------------------------------------------------
# 4. API
# ----------------------------------------------------------------------------
app = FastAPI(title="Scholarship FAQ Assistant")
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS,
                   allow_methods=["POST", "GET"], allow_headers=["Content-Type"])

_hits: dict[str, deque] = defaultdict(deque)


def check_rate(ip: str):
    now, q = time.time(), _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(429, "Too many questions. Please wait a minute and try again.")
    q.append(now)


class Message(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=1000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=40)


@app.get("/health")
def health():
    return {"status": "ok", "mock_mode": MOCK_MODE, "chunks": len(CHUNKS),
            "embeddings": CHUNK_VECTORS is not None, "model": None if MOCK_MODE else CHAT_MODEL}


@app.post("/chat")
def chat(req: ChatRequest, request: Request):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
    check_rate(ip)
    history = [m.model_dump() for m in req.messages][-MAX_HISTORY:]
    while history and history[0]["role"] != "user":   # Gemini needs a user turn first
        history.pop(0)
    if not history or history[-1]["role"] != "user":
        raise HTTPException(400, "The last message must be from the user.")
    # Retrieve using the latest question plus the previous one, for follow-ups like "and for Hilltop College?"
    users = [m["content"] for m in history if m["role"] == "user"]
    context = retrieve(" ".join(users[-2:]))
    try:
        reply = answer(history, context)
    except Exception as e:
        print(f"[chat] generation failed: {e}")
        raise HTTPException(502, f"The assistant is unavailable right now. Please email {HANDOFF_EMAIL}.")
    return {"reply": reply, "sources": sorted({c["section"] for c in context})}


# Serve the widget and demo page from the same server (handy for local testing)
from fastapi.staticfiles import StaticFiles  # noqa: E402

WIDGET_DIR = BASE_DIR.parent / "widget"
if WIDGET_DIR.exists():
    app.mount("/", StaticFiles(directory=WIDGET_DIR, html=True), name="widget")
