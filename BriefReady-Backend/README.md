# BriefReady Backend

Secure, modular FastAPI backend connecting the **BriefReady** Next.js frontend with the **BriefReady-AI** Python inference pipeline (`contract_adapter.py`, `domain_model.pkl`, `tfidf_vectorizer.pkl`, and Groq LLM modules).

---

## Architecture & Module Responsibilities

| Module | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI application factory, lifespan startup model loading, CORS, route handlers (`/api/analyze`, `/api/analyze-reply`, `/api/health`), and safe exception handlers. |
| `app/config.py` | Environment-driven configuration separating development, test, and production settings (`GROQ_API_KEY`, `CORS_ORIGINS`, `SESSION_SECRET`, rate limits, timeouts). |
| `app/schemas.py` | Strict Pydantic v2 request/response contracts matching `BriefReady-Frontend/src/types/results.ts`. |
| `app/security.py` | Control-character stripping, 20–5000 char enforcement, prompt-injection defense, sliding-window rate limiter, body-size limits, CSRF/Origin checks, HTTPS enforcement, and OWASP security headers. |
| `app/session_store.py` | Server-side session & clarification history store using HMAC-SHA256 signed `HttpOnly` cookies, ownership verification, and TTL eviction. |
| `app/ai_bridge.py` | Loads trusted AI assets once at startup, enforces concurrency & timeout bounds, runs `contract_adapter.py`, and handles Groq/provider errors safely. |
| `app/response_mapper.py` | Maps `contract_adapter` output into the exact frontend `ProjectAnalysisResponse` contract without fabricating requirements or evidence. |
| `app/logging_config.py` | Structured logging that records request activity, timings, and failures without logging API keys, session tokens, or private project content. |

---

## API Endpoints

### 1. `POST /api/analyze`
Initial project analysis.
- **Headers**: `Content-Type: application/json`, `X-Requested-With: BriefReady`
- **Body**: `{ "originalRequest": "<20-5000 chars>" }`
- **Response (`200 OK`)**: `ProjectAnalysisResponse` (`projectDomain`, `confirmed`, `unclear`, `missing`, `questions`, `brief`, `deliverables`) + `Set-Cookie: briefready_session=...; HttpOnly; SameSite=...`

### 2. `POST /api/analyze-reply`
Multi-round clarification and answer editing.
- **Headers**: `Content-Type: application/json`, `X-Requested-With: BriefReady` (plus `briefready_session` cookie)
- **Body**: `{ "originalRequest": "...", "history": [{ "id", "questionId", "question", "answer", "round", "submittedAt" }] }`
- **Response (`200 OK`)**: Updated `ProjectAnalysisResponse` preserving previous answers and updating requirements, questions, brief, and deliverables.

### 3. `GET /api/health`
Service and AI pipeline readiness check.
- **Response (`200 OK`)**: `{ "status": "ok" | "degraded", "aiReady": boolean, "modelLoaded": boolean }`

---

## Setup & Installation

1. Create a fresh virtual environment (do **not** reuse or deploy `BriefReady-AI/venv`):
   ```bash
   cd BriefReady-Backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   Set `GROQ_API_KEY`, `SESSION_SECRET` (32+ random characters in production), and `AI_PROJECT_DIR` (path to `BriefReady-AI/BriefReady-AI/BriefReady-AI`).

3. Start the backend server:
   - **Development**:
     ```bash
     uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
     ```
   - **Production** (behind a TLS-terminating reverse proxy):
     ```bash
     APP_ENV=production ENFORCE_HTTPS=true COOKIE_SECURE=true \
     uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
     ```

4. Verify health:
   ```bash
   curl http://127.0.0.1:8000/api/health
   ```

---

## Frontend Connection

In `BriefReady-Frontend/BriefReady-Frontend/.env.local` (see `.env.example`):
```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
```
In production, set `NEXT_PUBLIC_API_BASE_URL` to your HTTPS backend origin and add the frontend origin to `CORS_ORIGINS`. If frontend and backend are on different domains, set `COOKIE_SAMESITE=none` with `COOKIE_SECURE=true` over HTTPS.

---

## Running Tests

```bash
cd BriefReady-Backend
python -m pytest tests/test_api_and_security.py -v
```

---

## Production Security & Monitoring Checklist

- Terminate HTTPS at the reverse proxy/load balancer and set `ENFORCE_HTTPS=true`, `COOKIE_SECURE=true`, `APP_ENV=production`.
- Keep `GROQ_API_KEY` and `SESSION_SECRET` in server-side secret storage; never expose them to Next.js `NEXT_PUBLIC_*` variables.
- Keep `BriefReady-AI` model `.pkl` files and `.env` outside the Next.js `public/` directory.
- Monitor `briefready.*` logs for `429` rate-limit spikes, `403` CSRF/session mismatches, `502`/`504` AI provider failures, and inference latency.
