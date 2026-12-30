# Voxmora AI — Voice reception for every industry

**Discover qualified businesses. Configure a branded receptionist. Convert website conversations into callback and appointment requests.**

Voxmora is a self-hosted, cross-industry lead intelligence and website receptionist platform. It provides a browser-based voice and text demo with real persisted request records, rather than simulated bookings.

## Python v2 — recommended agentic runtime

Voxmora now also runs on **Python + FastAPI + LangGraph**. The existing dashboard and embed widget work with either backend. The Python edition adds real agent graphs, optional PostgreSQL, WebSocket turns and opt-in local Whisper transcription.

```bash
python -m venv .venv
# Activate your virtual environment, then:
pip install -r python/requirements.txt
cp python/.env.example .env
python python/app.py
```

Open **http://localhost:8000**. On Windows use `Copy-Item python/.env.example .env`; if you already have an .env, review and update it rather than overwriting it. See the [Python v2 quickstart, architecture, and limitations](python/README.md).

The sections below document the original Node.js runtime, retained for compatibility.

## What you can build

| Step | Workflow |
| --- | --- |
| Discover | Search a city and industry with the optional Google Places API (New), import your own list, or try clearly marked fictional leads. |
| Qualify | Rank prospects using explainable website, contact, review, and reported after-hours signals. Review the reasons and open an agent builder. |
| Configure | Enter a business website, choose an industry, set hours/time zone, and review a knowledge base. Optionally extract HTML title and description from a public website. |
| Embed | Copy a scoped JavaScript widget onto an authorized business website, or open its standalone receptionist preview. |
| Receive | Visitor speaks or types, explicitly consents to contact-data storage, supplies a number, and confirms a callback or appointment. |
| Follow up | Staff review actual stored records, update statuses, export CSV, cancel or delete records. |

### Industry presets

Real estate · Healthcare · Automotive · Education · Hospitality · Retail/e-commerce · Professional services · Home services · Financial services · Other businesses.

The profiles provide tailored service descriptions and appointment types. Sensitive-sector receptionists are for administrative enquiries only, not diagnosis, advice, eligibility decisions, or emergency triage.

## Architecture

```mermaid
flowchart LR
  A[Admin dashboard] --> B[Lead discovery / import]
  B --> C[Transparent lead ranking]
  C --> D[Agent builder]
  D --> E[(SQLite: agent profiles)]
  F[Business website] --> G[Embeddable iframe widget]
  G --> H[Browser STT / TTS + chat]
  H --> I[Server conversation state machine]
  E --> I
  I --> J{Visitor intent}
  J -->|Questions| K[Optional Ollama / compatible LLM]
  J -->|Callback or appointment| L[Consent + phone + confirmation]
  L --> M[(SQLite: request inbox)]
  M --> A
```

The LLM never books appointments or writes to the database. Server-side deterministic states validate consent, phone numbers and available slots. Each confirmed appointment is protected by a database uniqueness constraint. Optional AI is limited to FAQs grounded in administrator-reviewed data, with a fallback if unavailable.

## Run locally in two minutes

Requires Node.js **22.13+** (Node 24 recommended). There are no npm runtime dependencies.

```bash
git clone https://github.com/PSivaMallikarjun/voxmora-ai.git
cd voxmora-ai
cp .env.example .env
npm start
```

Open **http://localhost:3000**. On Windows copy the .env.example file with `Copy-Item .env.example .env`. A fictional Real Estate receptionist is preconfigured; the demo does not make real business contacts or bookings outside your local database.

## Demo walkthrough

1. Open **Lead intelligence**, choose Real estate and Gachibowli, Hyderabad, and run fictional demo discovery.
2. Inspect a prospect's score and click **Build agent**.
3. Set the business name, public HTTPS website, business hours/time zone and verified FAQs; create the receptionist.
4. Click **Preview**. Enable spoken replies and click the microphone (if available), or type.
5. Choose **Request a callback** → explicitly consent → enter a test number → confirm.
6. Choose **Book an appointment** → consent → phone → available date/time → confirm.
7. Open **Reception inbox**, refresh, and inspect the saved callbacks and appointments.

## Optional integrations

| Environment variable | Purpose |
| --- | --- |
| GOOGLE_PLACES_API_KEY | Enables live Google Places text search. API and billing must be enabled; fields including phone and website can be billable. Results are displayed transiently with attribution, not cached in the database. Comply with Google Maps Platform terms. |
| ENABLE_SITE_SCAN=true | Fetches only the public HTTPS page title and description, using pinned public IPv4 resolution, size/time limits and no redirects. Review extracted text before using it. |
| AI_BASE_URL | OpenAI-compatible API base, e.g. http://127.0.0.1:11434/v1 for Ollama. |
| AI_MODEL | Model to use for FAQ responses (blank keeps safe template-driven responses). |
| AI_API_KEY | Optional provider secret; never exposed in widget code. |
| ADMIN_TOKEN | Admin bearer token; required on any non-loopback deployment. |
| PUBLIC_URL | Public HTTPS server origin for generated embed snippets. |

### Local Ollama

Install Ollama, then pull a supported installed model, e.g. `ollama pull llama3.2`. Set `AI_BASE_URL=http://127.0.0.1:11434/v1` and `AI_MODEL=llama3.2` in .env and restart. In a container use an administrator-configured host address that can reach the Ollama service. The model is optional and runs on your chosen service; the app itself does not install, host, or download models.

Provider docs: [Google Places API fields](https://developers.google.com/maps/documentation/places/web-service/data-fields) · [Ollama OpenAI-compatible chat](https://docs.ollama.com/api/openai-chat-completions).

## Embedding a receptionist

The dashboard generates a script tag with the receptionist UUID. Paste it before the closing body tag on a website you own or have permission to change.

```html
<script src="https://your-voxmora-host.example/widget.js"
        data-agent="YOUR-AGENT-UUID" defer></script>
```

The site must permit the script and iframe origin in its Content Security Policy and delegate microphone access to the iframe where required. Microphone capture requires a supported browser and secure context (HTTPS or local development). Browser speech recognition may use the browser vendor's remote service; the application does not store raw audio. Spoken replies use browser synthesis. Text chat remains available without microphone support.

## Deployment

```bash
docker build -t voxmora-ai .
docker run --rm -p 3000:3000 -v voxmora-data:/app/data \\
  -e ADMIN_TOKEN=<YOUR_32_PLUS_CHARACTER_RANDOM_SECRET> \\
  -e PUBLIC_URL=https://voxmora.yourdomain.com \\
  voxmora-ai
```

Terminate HTTPS at a reverse proxy and keep a persistent data volume. Never commit secrets or the database. The application refuses insecure production configuration. Keep the single SQLite-backed instance behind the proxy; add proxy-level throttling, monitoring and backups before a public rollout.

## Project structure

```
voxmora-ai/
├── src/                    Business logic, HTTP server, providers, storage, conversations
├── public/                 Dashboard, standalone receptionist and embeddable widget
├── tests/                  Automated API and domain tests
├── .github/workflows/      CI checks
├── Dockerfile              Container image
├── .env.example            Optional integration configuration
└── package.json
```

## Verification

```bash
npm run check
npm test
```

The tests exercise the real HTTP API and SQLite store: authentication, consent, callback creation, appointment uniqueness, cancellation, lead ranking, profile validation, private-IP blocking, and AI FAQ fallback.

## Deployment boundaries

This is a working self-hosted MVP, not a managed enterprise SaaS service. Live Google Places requests and model calls require credentials/configuration. Browser microphone and speech output require browser permission/compatibility; language options configure speech recognition/synthesis, while workflows and templates are English. Booking slots are locally managed 30-minute weekday slots, not synchronized with Google Calendar or CRM. Callbacks are captured, not automatically dialed; no outbound communications are sent. A private administrator can view all configured business inboxes, so tenant isolation, SSO, retention policy, audit log, SMS/telephony, real calendar integration, stronger abuse prevention and load tests must be added before a multi-tenant production launch. Confirm site ownership and permission before embedding. Delete test/demo contact data after use.
