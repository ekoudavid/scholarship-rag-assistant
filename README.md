# Scholarship FAQ Assistant — a RAG chatbot for applicants

A retrieval-augmented generation (RAG) chatbot that answers scholarship applicants' questions **only** from an approved FAQ, replies in the applicant's language, and hands anything it can't answer to a human. It ships as a FastAPI backend plus a one-line embeddable chat widget for any website.

> Built from a real NGO use case: scholarship teams answer the same questions hundreds of times before each deadline, often for teenagers on mobile phones with limited data. The programme in this repo ("Kesho Scholars") and its FAQ are **fictional sample data**.

![Chat widget answering applicant questions](docs/screenshot.png)

---

## Features

- **Grounded answers.** Retrieves the relevant FAQ chunks and instructs the model to answer only from them. Unknown or unconfirmed items (`[TO CONFIRM]`) are referred to a human instead of guessed.
- **Multilingual.** Multilingual embeddings for retrieval; replies in the applicant's language (tested in English, French and Kiswahili).
- **Safe by design.** Never decides eligibility (explains criteria instead), never asks for personal data, stays on topic.
- **Embeddable widget.** One `<script>` tag adds a chat bubble to any site (Squarespace, WordPress, plain HTML). Shadow DOM keeps the site's CSS from breaking it; mobile-friendly and keyboard accessible.
- **Production basics.** API key kept server-side, per-IP rate limiting, CORS allow-list, input validation, graceful fallbacks when the AI or embeddings are unavailable, embedding cache.
- **Mock mode.** Runs with no API key, showing the retrieved chunks — useful for testing retrieval and for trying the project in two minutes.

## How it works

```mermaid
flowchart LR
    A[Applicant on website] -->|question| W[Chat widget<br/>widget.js]
    W -->|POST /chat| B[FastAPI backend]
    B --> E[Embed question<br/>Gemini embeddings]
    E --> R[Cosine similarity<br/>top-6 FAQ chunks]
    K[(knowledge_base.md<br/>chunked + embedded<br/>at startup)] --> R
    R --> G[Gemini<br/>rules + chunks + chat history]
    G -->|answer| W
```

1. **Chunking.** The Markdown FAQ is split into one chunk per bullet, each prefixed with its section heading so it stands on its own (`[Hilltop College] Deadline: …`).
2. **Indexing.** Chunks are embedded once at startup and cached; the cache rebuilds automatically when the FAQ changes.
3. **Retrieval.** Each question (plus the previous one, so follow-ups like "and for Hilltop?" work) is embedded and matched by cosine similarity.
4. **Generation.** The top chunks, a fixed rule set and the recent conversation go to the model at low temperature.

**Why this design:** the FAQ is small and changes often, so a Markdown file that non-technical staff can edit beats a database; in-memory NumPy search is instant at this size and has no extra infrastructure. The retrieval layer is isolated, so swapping in a vector database later is a contained change.

## Tech stack

Python · FastAPI · Google Gemini (generation + embeddings) · NumPy · vanilla JavaScript (no framework) · Docker · pytest

## Quick start (about 5 minutes)

```bash
git clone https://github.com/ekoudavid/scholarship-rag-assistant.git
cd scholarship-rag-assistant/backend
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # add a free Gemini key, or leave empty for mock mode
python -m uvicorn app:app --reload --port 8000
```

Open http://localhost:8000 and click the chat bubble.

- **No key?** Leave `GEMINI_API_KEY` empty: the bot runs in mock mode and shows the FAQ chunks it retrieved.
- **Free key:** create one in Google AI Studio and paste it into `.env`. Never commit `.env` (it's in `.gitignore`).
- **Anaconda users:** run `conda deactivate` first and start the server with `python -m uvicorn` so the virtual environment's packages are used.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

Tests run in mock mode and cover chunking, retrieval, the chat endpoint, input validation and rate limiting.

## Use it for your own FAQ

1. Replace `backend/knowledge_base.md` — keep `## Section` headings and one fact per `- ` bullet. Mark unknowns with `[TO CONFIRM]`.
2. Set `BOT_NAME`, `PROGRAMME_NAME` and `HANDOFF_EMAIL` in `.env`.
3. Embed the widget on your site:

```html
<script src="https://YOUR-BACKEND/widget.js"
        data-api="https://YOUR-BACKEND"
        data-title="Scholarship Assistant"
        data-subtitle="Scholarships 2027"
        data-email="help@your-org.org"
        data-color="#1e3a5f" data-accent="#f4a63a" defer></script>
```

## Deploy

Any Docker host works (Render, Google Cloud Run, Railway, Fly.io). Build from the included `Dockerfile`, set the variables from `.env.example` in the host's settings (the API key goes there, never in the code), and add your website to `ALLOWED_ORIGINS`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | empty | Empty = mock mode |
| `CHAT_MODEL` | `gemini-3.5-flash-lite` | Model that writes answers |
| `EMBED_MODEL` | `gemini-embedding-001` | Embedding model |
| `BOT_NAME` / `PROGRAMME_NAME` | Scholarship Assistant / Kesho Scholars | Used in the system rules |
| `HANDOFF_EMAIL` | help@example.org | Where unanswerable questions are referred |
| `ALLOWED_ORIGINS` | localhost | Websites allowed to call the API |
| `RATE_LIMIT_PER_MIN` | 10 | Questions per visitor per minute |
| `TOP_K` | 6 | Chunks retrieved per question |

## Project structure

```
backend/
  app.py               RAG backend: chunking, embeddings, retrieval, generation, API
  knowledge_base.md    The FAQ (fictional sample)
  .env.example         Settings template
widget/
  widget.js            Embeddable chat bubble
  index.html           Demo page
tests/test_app.py      pytest suite (mock mode)
Dockerfile
```

## Limitations and next steps

- Rate limiting is in-memory (per server instance); a shared store such as Redis is needed for multiple instances.
- No conversation logging yet. A privacy-safe log of unanswered questions would show staff which FAQ items to add.
- Possible additions: a WhatsApp channel, a local open-source model option (no API key), and an evaluation set to measure answer accuracy over time.

## Privacy

The bot never requests personal information and the widget tells users not to share it. The backend stores no conversations. Questions are sent to the model provider to generate answers, so review your provider's data terms before deploying, especially where users may be minors.

## Author

**David Ekou** — MEAL and data professional, Kampala.

## License

MIT — see [LICENSE](LICENSE).
