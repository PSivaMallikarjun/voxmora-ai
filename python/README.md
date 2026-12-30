# Voxmora AI v2 — Python agentic backend

This edition makes Python/FastAPI and LangGraph the server-side intelligence layer, while preserving the existing browser dashboard, widget, API paths and optional Node.js runtime.

## Run it

From the repository root (Python 3.11+ recommended, tested on 3.12):

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate
pip install -r python/requirements.txt
cp python/.env.example .env
python python/app.py
```

Windows: use `Copy-Item python/.env.example .env` instead of cp. If an old Node .env exists, review it instead of overwriting secrets or settings; set PORT=8000 and PUBLIC_URL=http://localhost:8000 to follow these instructions.

Open **http://localhost:8000**. Test fictional lead discovery, create an agent, preview voice/chat, request a callback, book an appointment and check the inbox. No paid API is required for that path.

## Multi-agent architecture

```mermaid
flowchart LR
    A[Dashboard] --> D[Discovery agent]
    D --> Q[Qualification agent]
    Q --> R[Ranking agent]
    R --> A
    W[Voice widget] --> F[FastAPI]
    F --> G[LangGraph intent router]
    G --> X[Emergency guard]
    G --> K[Grounded FAQ agent]
    G --> B[Callback and booking agent]
    K --> O[Optional Ollama / compatible model]
    B --> C[Consent + phone + slot + confirm]
    C --> S[(SQLite or PostgreSQL)]
    S --> A
    W --> T[Optional local Whisper]
    T --> W
```

Actual compiled LangGraph StateGraphs implement discovery → qualification → ranking, and intent routing → FAQ / workflow / emergency guard. Models cannot write to the database. A deterministic booking transaction checks the session state and slot uniqueness before persisting information. Callback and appointment requests are actual database records, not automatically placed phone calls or externally confirmed appointments.

### Modules

| Module | Responsibility |
|---|---|
| app.py | FastAPI, authentication, rate limits, static widget, HTTP and WebSocket turns |
| agents.py | Two compiled LangGraph workflows |
| domain.py / industries.json | Ten industry templates, lead scoring, phone and slot validation |
| repository.py | SQLite / PostgreSQL persistence, transactions, idempotency |
| providers.py | Google Places, safe website metadata, OpenAI-compatible FAQ |
| voice.py | Opt-in local faster-whisper transcription |
| receptionist.html / .js | Python widget with optional local audio recording |
| test_backend.py | End-to-end API and domain tests |

## Optional providers

- **Ollama:** pull a model with Ollama; configure AI_MODEL and AI_BASE_URL (defaults to http://127.0.0.1:11434/v1). Model calls are used for reviewed FAQ knowledge only; booking stays deterministic.
- **Google Places API:** configure GOOGLE_PLACES_API_KEY. Use official API, attribution and applicable billing/terms. The server does not scrape Google Maps.
- **PostgreSQL:** set DATABASE_URL to a PostgreSQL DSN. Schema is created on first start. Local SQLite is the default. The Python database is separate from the Node.js demo database; backup/export existing data before migrating. You may explicitly import data as part of a reviewed migration.
- **Local Whisper:** install `pip install -r python/requirements-voice.txt`, obtain a compatible faster-whisper model on your machine, and set WHISPER_MODEL_PATH to the existing model directory. The widget offers a local recording option; explicit user consent is requested, then audio is transcribed on the server and the temporary recording deleted. Model files are deliberately not bundled. Browser speech synthesis and recognition remain available, and users can review transcripts before sending.
- **WebSocket:** connect to `/api/widget/{agent_id}/ws`, then send JSON with the session ID and message, and receive JSON with text/actions/slots/receipt. The existing UI uses HTTP for turns; WebSocket is a supported text-message transport, not streaming audio.
- **Speech languages:** browser voice can use English, Telugu, or Hindi when supported. A few intent and consent keywords are recognized; the receptionist's deterministic prompts and slot controls are English. A fully localized workflow requires translation and evaluation.

## Docker

Build from the repository root:

```bash
docker build -f python/Dockerfile -t voxmora-ai-python .
docker run --rm -p 8000:8000 -v voxmora-py-data:/app/data \
  -e ADMIN_TOKEN=your-32-plus-character-random-secret \
  -e PUBLIC_URL=https://your-host.example voxmora-ai-python
```

Use HTTPS through a reverse proxy. Keep a persistent volume or use PostgreSQL. Restrict API keys, secure access to admin endpoints, disable external LangSmith tracing, and set retention/backup procedures. The Docker image does not bundle Whisper to avoid downloading models or huge dependencies; build a custom image if needed.

## Verification

```bash
python -m unittest discover -s python -p 'test_*.py' -v
node --check python/receptionist.js
```

Tests exercise real LangGraph nodes, SQLite, auth, widget, session scope, booking conflicts, lead qualification, WebSocket, consent and unavailable Whisper handling. PostgreSQL requires an actual server to verify; live Google, Ollama and Whisper inference require credentials/models and are not included in automated offline tests. This is a self-hosted MVP, not an enterprise multi-tenant or telephony platform. See the original project README for broader product boundaries.
