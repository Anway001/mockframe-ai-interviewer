# MockFrame – Free AI Mock Interview Practice

**Live demo:** [https://anway-mockframe.streamlit.app/](https://anway-mockframe.streamlit.app/)

MockFrame is a free AI mock interviewer for resume-based mock interviews and technical interview practice. Upload a PDF or DOCX resume, choose a target role, and practice role-specific questions in Text mode or with an optional Beyond Presence video avatar. Every session ends with an actionable AI-powered scorecard covering technical depth, resume alignment, answer structure, and clarity.

## Why MockFrame

- **Free AI mock interview:** start practicing without a paid domain, paid hosting, or paid LLM plan. The app runs on Streamlit Community Cloud with free-tier Groq inference.
- **Resume-based mock interview:** questions are grounded in the skills, projects, and experience extracted from your own resume.
- **AI interview practice in two modes:** focused text Q&A or a face-to-face video avatar interview.
- **Interview preparation tool with feedback:** rubric scores, strengths, gaps, next study actions, per-question breakdowns, and downloadable reports.
- **Technical interview practice:** tailored questions for backend, data, and other technical roles, with optional job-description context.
- **HR demo sandbox:** try the AI interviewer with sample candidate data before creating an account.

## Features

- **Resume upload and parsing:** in-memory PDF/DOCX text extraction (up to 5 MB), shown back for review before the interview starts.
- **Role-specific AI interviewer:** Groq free-tier LLM analyzes your resume, target role, and optional job description to generate adaptive questions and follow-ups.
- **Text Interview Mode:** fast multi-turn chat practice with answer-by-answer evaluation.
- **Video Avatar Interview Mode (optional):** Beyond Presence embed with automatic transcript capture through the native conversation API, an external webhook transcript store, or browser speech recognition fallback.
- **Interview scorecard:** overall score, four rubric categories, strengths, gaps, next study actions, and per-question feedback with stronger sample answers.
- **Report export:** download the scorecard as Markdown or JSON; PDF export helpers live in `src/services/report_export.py`.
- **Accounts and history:** email/password sign-up and login with salted scrypt hashes, plus local SQLite interview history.
- **Demo sandbox:** three demo launches and five questions per run, with a scripted fallback when no Groq key is configured.
- **Privacy-minded defaults:** resume files are kept in memory and are not written to disk.

## Technology stack

- **Python 3.11+**
- **Streamlit** – one process serves the landing page, authentication, setup, interview, and scorecard.
- **Groq API** – free-tier LLM inference with retries and model fallback handling.
- **Beyond Presence** – optional video avatar embed and conversation transcript API.
- **Pydantic** – structured resume and score schemas.
- **pypdf / python-docx** – resume parsing.
- **SQLite** – local auth and interview history for development.
- **reportlab** – PDF report export.

## Screenshots

No screenshots are currently checked into the repository. The live landing page and demo sandbox are available at [https://anway-mockframe.streamlit.app/](https://anway-mockframe.streamlit.app/).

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
BEYOND_PRESENCE_EMBED_URL = "https://bey.chat/<agent-id>"
BEYOND_PRESENCE_API_KEY = "<studio-api-key>"
BEYOND_PRESENCE_API_BASE_URL = "https://api.bey.dev"
BEYOND_PRESENCE_TRANSCRIPT_API_URL = ""
BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN = ""
BEYOND_PRESENCE_SESSION_QUERY_PARAM = "session_id"
```

Groq handles resume analysis, interview questions, and report scoring. The client retries rate limits with exponential backoff and tries configured model fallbacks. Beyond Presence requires a provider-issued embeddable HTTPS URL and any provider-side setup; this app reports its configured/fallback state but does not provision a provider session. The same Studio API key (`BEYOND_PRESENCE_API_KEY`) also powers automatic transcript retrieval below.

### Automatic Video Transcript Sync

The candidate never starts a separate listening or transcription process. Video mode retrieves the conversation automatically, in this priority order:

1. **Native Beyond Presence conversation API (primary).** Beyond Presence Managed Agents expose `GET /v1/conversations` and `GET /v1/conversations/{id}/messages` at `https://api.bey.dev` (authenticated with the `x-api-key` header — see <https://docs.bey.dev/concepts/api>). Messages come back chronological and speaker-identified (`sender: ai|user`, with `sent_at`), which MockFrame normalizes to interviewer/candidate turns, preserving order and timestamps. No webhook server is needed (Streamlit cannot receive webhooks; polling the same underlying data over REST is the equivalent). Just set `BEYOND_PRESENCE_EMBED_URL` and `BEYOND_PRESENCE_API_KEY`.
2. **External `call_ended` webhook transcript store (fallback).** If you already run a webhook receiver, MockFrame can poll it via `BEYOND_PRESENCE_TRANSCRIPT_API_URL` (see below).
3. **Auto-started browser speech capture (last resort).** Only when neither automatic source is configured (or via the "Use Automatic Browser Capture" button), the browser Web Speech API component starts listening automatically — no Start/Stop clicks per answer; a pause between answers saves each answer separately. It is not rendered at all when an automatic source is configured, so the microphone is never captured twice. Note it captures candidate speech only (no avatar question text), needs Chrome/Web Speech support and microphone permission, and should be treated as a degraded fallback.

**Conversation correlation.** Bey does not report the conversation ID back to the parent iframe, so MockFrame resolves it by agent ID (parsed from the embed URL), `started_at` at/after the MockFrame session start, excluding conversations already claimed by another MockFrame session in the database (claim-once). If auto-detection cannot find your call (for example, you changed agents), paste the Beyond Presence conversation/call ID from the Studio conversation link into the optional field in Video Mode — that ID is then used directly. Running several interviews on the same agent at the same moment is the one case where pasting the ID is more certain than auto-detection.

**While the interview runs**, the app polls every five seconds, appends new Q&A turns as they appear, and saves a transcript snapshot (`interview_transcripts` table) after each sync — so closing the tab mid-interview does not lose captured messages. The snapshot ends as `finalized` (call completed and fully retrieved) or `incomplete` (ended with turns outstanding).

**Completion workflow** (candidate presses **End & Score Interview**):

1. Finalize: stop fallback listening if active and retrieve all available messages one last time.
2. Verify completeness: a Bey conversation with status `completed` (end the call inside the avatar for this), no trailing unanswered question, and turn count versus the planned question count.
3. Store the terminal transcript snapshot in the database.
4. Trigger AI evaluation (Groq scorecard, deterministic rubric fallback) and save the generated report with the interview history.
5. Show the report immediately (the in-page frontend is notified by the phase transition to `report`).

If the avatar call is still ongoing when End & Score is pressed, the turns retrieved so far are scored as a partial session; if the completed call arrives later, the poller transitions to scoring automatically. With no turns retrieved at all, the app offers the clearly marked resume/role-only unverified estimate or Text Mode instead of inventing a transcript.

#### Fallback: external webhook transcript store

The Beyond Presence iframe is cross-origin; MockFrame does not scrape its Conversation drawer or inspect iframe DOM. If you use the webhook-store fallback, configure the provider's `call_ended` webhook to POST to your public receiver, persist each completed call keyed by `session_id`/`call_id`, and expose a read-only HTTPS endpoint at `BEYOND_PRESENCE_TRANSCRIPT_API_URL`. MockFrame polls it every five seconds with `session_id` and `call_id` query parameters and, when configured, an `Authorization: Bearer <BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN>` header. The endpoint should return HTTP 200 JSON only after the call has ended, with either normalized `turns` or a `transcript` string (MockFrame then tries Groq structuring, then a deterministic labeled-speaker parser):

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

Do not expose the store publicly; authenticate the read endpoint and keep provider secrets in deployment secrets or environment variables.

## Accounts, demo, and privacy

Sign-up requires a valid-looking email and a password of at least eight characters. Development credentials are stored in local SQLite using per-user random salts and `hashlib.scrypt`. This local auth store is not a production identity service; use a managed identity provider or external database before public deployment. Logout clears the current Streamlit session identity.

The demo preloads Maya Chen's sample resume and role. When configured, it runs the same live Groq interview and scorecard services as a normal session; this uses the configured API quota and has three launches/five questions per demo caps. HR can switch between Text and Beyond Presence video modes when the avatar URL is configured. Without a Groq key, it falls back to a scripted preview. Real resume uploads are size-limited to 5 MB, parsed in memory, and not saved as files. Real interview history is stored locally in SQLite and associated with the signed-in email; configure durable PostgreSQL/Supabase persistence before multi-instance production hosting.

## SEO and discoverability

The app is publicly reachable at [https://anway-mockframe.streamlit.app/](https://anway-mockframe.streamlit.app/). Search-engine optimizations are intentionally limited to methods Streamlit Community Cloud supports:

- `st.set_page_config(page_title=...)` sets the page title (`MockFrame – Free AI Mock Interview Practice`) and favicon.
- The landing page has one descriptive `H1`, keyword-aware `H2`/`H3` headings, an intro paragraph, feature descriptions, internal section navigation, a visible start-practice link, and a descriptive footer.
- Streamlit Community Cloud prerenders the landing HTML for crawlers such as Googlebot and Bingbot, including the title, canonical URL, and Open Graph tags.
- No sitemap, `robots.txt`, or verification file is added, because Community Cloud does not serve custom root-level files for apps.
- A `<meta name="description">` tag and the Google Search Console HTML-tag verification meta tag cannot be placed in the top-level `<head>` of a `*.streamlit.app` app; `st.markdown` HTML renders in the body and Search Console's verification crawler receives the app shell. See [docs/SEO.md](docs/SEO.md) for the audit, limitations, and a free indexing checklist.

## Current file tree

```text
.streamlit/config.toml             Streamlit light theme
app.py                              Single-server router, landing page, and Streamlit views
docs/SEO.md                         SEO audit, Streamlit Cloud limitations, and free indexing checklist
src/styles.py                       Shared palette and component styling
src/models/schemas.py               Pydantic resume and score schemas
src/services/auth.py                Local scrypt auth
src/services/avatar_beyond.py       Beyond Presence URL checks, native conversation transcript API, transcript-store polling
src/services/database.py            Local SQLite interview history, transcript snapshots, conversation claims
src/services/demo_data.py           Demo candidate, transcript, and report
src/services/groq_client.py         Groq client, retries, and model fallback
src/services/llm_groq.py            Groq LLM interface entry point
src/services/interview_engine.py    Resume-aware questions and evaluation
src/services/scoring.py             Structured scorecard and deterministic fallback
src/components/speech_capture/      Fallback-only auto-started browser Speech Recognition component
src/services/report_export.py       Markdown and PDF report export
src/services/resume_parser.py       In-memory PDF/DOCX extraction
requirements.txt                    Python dependencies
```

## Roadmap

- Move local auth and interview history to PostgreSQL or Supabase, with user-scoped history and score trends.
- Add an interviewer portal for sample transcripts, rubrics, and calibration notes.
- Add startup checks for required API keys, plus retries and monitoring tuned to provider quotas.
- Add an optional Beyond Presence webhook receiver service (`message`/`call_ended` events) for deployments that prefer push delivery over REST polling.
- Add end-to-end browser checks at desktop and mobile widths.

## Verify

```powershell
python -m pytest -q
```

A no-key visual/demo smoke check is also available with Streamlit's `AppTest`:

```powershell
.\.venv\Scripts\python.exe -c "from streamlit.testing.v1 import AppTest; app=AppTest.from_file('app.py').run(); print('exceptions:', len(app.exception)); print('landing:', any('Free AI mock interview practice' in x.value for x in app.markdown))"
```
