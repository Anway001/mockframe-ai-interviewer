# AI Mock Interviewer

MockFrame is a resume-aware interview practice app served entirely by one Streamlit process. The landing page, authentication, demo sandbox, candidate setup, interview, and scorecard all run under `streamlit run app.py`; there is no Flask, FastAPI, Node, or separate static server.

## Run locally

From the repository root in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `.env` to enable real interviews and the live HR demo. The no-key scripted demo still works without it. `BEYOND_PRESENCE_EMBED_URL` is optional; without a valid HTTPS URL, Video Avatar mode displays a clear Text mode fallback.

```powershell
streamlit run app.py
```

Open `http://localhost:8501`. The landing page is always the first view, including when a URL contains `?page=interview`. Use the landing controls to sign up/log in, start an interview, or enter the no-signup HR demo. With `GROQ_API_KEY` set, the demo tests live resume analysis, adaptive questions, answer evaluation, and scoring using Groq quota; without it, it uses the scripted fallback. Demo launches are capped at three per Streamlit browser session, with five questions per run.

After code or theme changes, hard-refresh the browser with **Ctrl + Shift + R**. For a full restart, stop the Streamlit process with **Ctrl + C** in its terminal, then rerun `streamlit run app.py`.

The included convenience script also starts this same Streamlit process:

```powershell
.\run_project.ps1
```

## Configuration

Local values go in `.env` (not committed). Streamlit Community Cloud values belong in App settings → Secrets. The `.streamlit/config.toml` file sets the light theme and shared palette.

```toml
GROQ_API_KEY = "your_groq_api_key"
GROQ_MODEL = "llama-3.3-70b-versatile"
GROQ_FALLBACK_MODELS = "llama-3.1-8b-instant,llama-3.3-70b-versatile"
BEYOND_PRESENCE_EMBED_URL = "https://your-provider-embed-url"
BEYOND_PRESENCE_API_KEY = ""
BEYOND_PRESENCE_TRANSCRIPT_API_URL = "https://your-domain.example/api/video-transcripts"
BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN = ""
BEYOND_PRESENCE_SESSION_QUERY_PARAM = "session_id"
```

Groq handles resume analysis, interview questions, and report scoring. The client retries rate limits with exponential backoff and tries configured model fallbacks. Beyond Presence requires a provider-issued embeddable HTTPS URL and any provider-side setup; this app reports its configured/fallback state but does not provision a provider session.

### Automatic Video Transcript Sync

The Beyond Presence iframe is cross-origin. MockFrame does not scrape its Conversation drawer, inspect iframe DOM, or use CORS to access it. For automatic full Q&A capture, configure a separate public HTTPS webhook receiver and a shared durable store; Streamlit is not an inbound webhook host.

1. Configure the provider's `call_ended` webhook to POST its event to your public receiver. Validate the provider signature/shared secret before accepting the event.
2. Persist each completed call in a shared database or store keyed by `session_id` and `call_id`. The app adds its generated `session_id` to the embed URL using `BEYOND_PRESENCE_SESSION_QUERY_PARAM`; configure the provider/webhook integration to copy that value into event metadata when supported. If the provider supplies its own call ID, enter it in Video Mode.
3. Expose a read-only HTTPS endpoint at `BEYOND_PRESENCE_TRANSCRIPT_API_URL`. MockFrame polls it every five seconds with `session_id` and `call_id` query parameters and, when configured, an `Authorization: Bearer <BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN>` header.

The endpoint should return HTTP 200 JSON only after the call has ended. It may return normalized turns or raw transcript text:

```json
{
	"event": "call_ended",
	"event_id": "provider-event-123",
	"session_id": "mockframe-session-id",
	"call_id": "provider-call-id",
	"turns": [
		{"question": "How did you secure the API?", "answer": "I used short-lived JWTs and tested expiry."}
	]
}
```

Alternatively, include a `transcript` string; MockFrame will try Groq structuring and then a deterministic labeled-speaker parser. The receiver/API and Streamlit app must share the same database or object store. Do not expose the store publicly; authenticate the read endpoint and keep provider secrets in deployment secrets or environment variables. The optional in-browser Speech Recognition control captures candidate speech only; the avatar's question text remains isolated unless the webhook supplies it. Browser speech recognition support and microphone permission depend on the browser and secure context. With neither source available, the app offers a clearly marked resume/role-only unverified estimate or Text Mode.

## Accounts, demo, and privacy

Sign-up requires a valid-looking email and a password of at least eight characters. Development credentials are stored in local SQLite using per-user random salts and `hashlib.scrypt`. This local auth store is not a production identity service; use a managed identity provider or external database before public deployment. Logout clears the current Streamlit session identity.

The demo preloads Maya Chen's sample resume and role. When configured, it runs the same live Groq interview and scorecard services as a normal session; this uses the configured API quota and has three launches/five questions per demo caps. HR can switch between Text and Beyond Presence video modes when the avatar URL is configured. Without a Groq key, it falls back to a scripted preview. Real resume uploads are size-limited to 5 MB, parsed in memory, and not saved as files. Real interview history is stored locally in SQLite and associated with the signed-in email; configure durable PostgreSQL/Supabase persistence before multi-instance production hosting.

## Current file tree

```text
.streamlit/config.toml             Streamlit light theme
app.py                              Single-server router and Streamlit views
src/styles.py                       Shared palette and component styling
src/models/schemas.py               Pydantic resume and score schemas
src/services/auth.py                Local scrypt auth
src/services/avatar_beyond.py       Beyond Presence URL checks and transcript-store polling
src/services/database.py            Local SQLite interview history
src/services/demo_data.py           Demo candidate, transcript, and report
src/services/groq_client.py         Groq client, retries, and model fallback
src/services/llm_groq.py            Groq LLM interface entry point
src/services/interview_engine.py    Resume-aware questions and evaluation
src/services/scoring.py             Structured scorecard and deterministic fallback
src/components/speech_capture/      Optional browser Speech Recognition component
src/services/report_export.py       Markdown and PDF report export
src/services/resume_parser.py       In-memory PDF/DOCX extraction
requirements.txt                    Python dependencies
```

## Roadmap

- Move local auth and interview history to PostgreSQL or Supabase, with user-scoped history and score trends.
- Add an interviewer portal for sample transcripts, rubrics, and calibration notes.
- Add startup checks for required API keys, plus retries and monitoring tuned to provider quotas.
- Extend Beyond Presence lifecycle handling with provider-specific connection and disconnect callbacks.
- Add end-to-end browser checks at desktop and mobile widths.

## Verify

```powershell
python -m pytest -q
```

A no-key visual/demo smoke check is also available with Streamlit's `AppTest`:

```powershell
.\.venv\Scripts\python.exe -c "from streamlit.testing.v1 import AppTest; app=AppTest.from_file('app.py').run(); print('exceptions:', len(app.exception)); print('landing:', any('Make your next interview' in x.value for x in app.markdown))"
```
