import html
import hashlib
import json
import logging
import os
from pathlib import Path
import uuid

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

st.set_page_config(page_title="MockFrame | AI Mock Interviewer", page_icon="M", layout="wide")

from src.models.schemas import ResumeAnalysis
from src.services.auth import create_user, init_auth_db, verify_user
from src.services.avatar_beyond import (
    add_session_correlation,
    avatar_configuration,
    load_call_ended_transcript,
    upsert_speech_answer,
)
from src.services.database import init_db, list_interviews, save_interview
from src.services.demo_data import DEMO_PROFILE, DEMO_RESUME, DEMO_TRANSCRIPT
from src.services.interview_engine import InterviewEngine
from src.services.llm_groq import GroqService
from src.services.resume_parser import extract_resume_text
from src.services.scoring import (
    build_scorecard,
    build_unverified_resume_scorecard,
    build_video_scorecard,
    deterministic_scorecard,
    video_turns_to_conversation,
)
from src.styles import apply_styles

speech_capture_component = components.declare_component(
    "browser_speech_capture",
    path=str(Path(__file__).parent / "src" / "components" / "speech_capture"),
)

logger = logging.getLogger("mockframe.interview")

load_dotenv()
secrets_paths = (
    Path.home() / ".streamlit" / "secrets.toml",
    Path.cwd() / ".streamlit" / "secrets.toml",
)
if any(path.is_file() for path in secrets_paths):
    for setting in (
        "GROQ_API_KEY", "GROQ_MODEL", "GROQ_FALLBACK_MODELS",
        "BEYOND_PRESENCE_EMBED_URL", "BEYOND_PRESENCE_API_KEY",
        "BEYOND_PRESENCE_TRANSCRIPT_API_URL", "BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN",
        "BEYOND_PRESENCE_SESSION_QUERY_PARAM",
    ):
        if setting not in os.environ:
            try:
                os.environ[setting] = str(st.secrets[setting])
            except Exception:
                pass

apply_styles()
init_db()
init_auth_db()
st.session_state.setdefault("phase", "landing")
st.session_state.setdefault("transcript", [])
st.session_state.setdefault("question_number", 0)
st.session_state.setdefault("messages", [])
st.session_state.setdefault("q_index", 0)
st.session_state.setdefault("answered_count", 0)
st.session_state.setdefault("total_questions", 0)
st.session_state.setdefault("video_turns", [])
st.session_state.setdefault("video_end_requested", False)
st.session_state.setdefault("video_session_id", "")
st.session_state.setdefault("video_call_id", "")
st.session_state.setdefault("video_last_event_fingerprint", "")
st.session_state.setdefault("video_last_stt_capture_id", "")
st.session_state.setdefault("video_stt_status", "idle")
st.session_state.setdefault("video_capture_notice", "")
st.session_state.setdefault("video_stt_error", "")
st.session_state.setdefault("video_answers", [])
st.session_state.setdefault("listening_active", False)
st.session_state.setdefault("video_stop_pending", False)
st.session_state.setdefault("unverified_session", False)
st.session_state.setdefault("asked_questions", [])
st.session_state.setdefault("answer_notes", [])
st.session_state.setdefault("interview_errors", [])
if not st.session_state.messages and st.session_state.transcript:
    st.session_state.messages = [
        {"role": "assistant" if item.get("role") == "interviewer" else "user", "content": item.get("content", "")}
        for item in st.session_state.transcript
    ]
if not st.session_state.asked_questions:
    st.session_state.asked_questions = [
        item.get("content", "") for item in st.session_state.messages if item.get("role") == "assistant"
    ]
if st.session_state.q_index == 0:
    st.session_state.q_index = sum(item.get("role") == "user" for item in st.session_state.messages)
st.session_state.setdefault("demo_sessions", 0)
st.session_state.setdefault("is_demo", False)
st.session_state.setdefault("demo_ai_enabled", False)
st.session_state.setdefault("demo_ai_error", "")
st.session_state.setdefault("authenticated_user", "")


def diagnostic_error(exc):
    message = f"{type(exc).__name__}: {exc}"
    api_key = os.getenv("GROQ_API_KEY", "")
    return message.replace(api_key, "[REDACTED]") if api_key else message


def append_video_turns(turns):
    imported = st.session_state.setdefault("video_turns", [])
    existing = {
        (item["question"].strip().lower(), item["answer"].strip().lower())
        for item in imported
    }
    added = 0
    for item in turns:
        question = " ".join(str(item.get("question", "")).split())
        answer = " ".join(str(item.get("answer", "")).split())
        key = (question.lower(), answer.lower())
        if not question or not answer or key in existing:
            continue
        imported.append({"question": question, "answer": answer})
        existing.add(key)
        messages, transcript = video_turns_to_conversation([{"question": question, "answer": answer}])
        st.session_state.messages.extend(messages)
        st.session_state.transcript.extend(transcript)
        st.session_state.asked_questions.append(question)
        added += 1
    st.session_state.q_index = len(imported)
    st.session_state.answered_count = len(imported)
    st.session_state.total_questions = max(
        st.session_state.get("question_count", 1), len(imported)
    )
    return added


def sync_browser_speech_result(result):
    if not isinstance(result, dict):
        return
    status = str(result.get("status", "idle"))
    if st.session_state.get("video_stop_pending"):
        st.session_state.listening_active = False
    else:
        st.session_state.listening_active = bool(
            result.get("listening_active", status in {"recording", "listening", "restarting"})
        )
    st.session_state.video_stt_status = status
    error = str(result.get("error", ""))
    st.session_state.video_stt_error = error
    if status in {"captured", "stopped", "error", "unsupported"}:
        st.session_state.video_stop_pending = False
    upsert_speech_answer(st.session_state.video_answers, result)


def finalize_speech_answers():
    if st.session_state.video_turns:
        return 0
    turns = []
    for answer in st.session_state.video_answers:
        text = " ".join(str(answer.get("text", "")).split())
        if not text or answer.get("added_to_turns"):
            continue
        turns.append({
            "question": "[Candidate answer captured by browser speech recognition; avatar prompt was not available to Streamlit]",
            "answer": text,
        })
        answer["added_to_turns"] = True
    return append_video_turns(turns) if turns else 0


@st.fragment(run_every="5s")
def poll_video_call_ended_transcript():
    if st.session_state.get("mode") != "Video Avatar":
        return
    api_url = os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_URL", "").strip()
    if not api_url:
        st.caption("Automatic transcript sync is not configured. Enable browser speech capture below or switch to Text Mode.")
        return
    try:
        engine = st.session_state.get("engine")
        groq = getattr(engine, "groq", None)
        result = load_call_ended_transcript(
            st.session_state.get("video_session_id", ""),
            st.session_state.get("video_call_id", ""),
            groq=groq,
        )
    except Exception as exc:
        st.caption(f"Transcript sync check failed: {diagnostic_error(exc)}")
        return
    if not result.get("ready"):
        st.caption(result.get("error") or "Waiting for a stored call_ended transcript.")
        return
    fingerprint = result.get("event_id") or hashlib.sha256(
        json.dumps(result.get("turns", []), sort_keys=True).encode("utf-8")
    ).hexdigest()
    if fingerprint != st.session_state.get("video_last_event_fingerprint"):
        added = append_video_turns(result["turns"])
        st.session_state.video_last_event_fingerprint = fingerprint
        if added:
            st.success(f"Webhook transcript synced: {len(st.session_state.video_turns)} turns captured.")
        if st.session_state.get("video_end_requested") and st.session_state.get("video_turns"):
            st.session_state.partial_session = len(st.session_state.video_turns) < st.session_state.question_count
            st.session_state.phase = "scoring"
            st.rerun()
    else:
        st.caption(f"Webhook transcript synced · {len(st.session_state.video_turns)} turns captured.")

# Only explicit landing action links are handled; all other query parameters are cleared.
landing_action = st.query_params.get("mf_action", "")
if st.query_params:
    st.query_params.clear()


def begin_demo():
    if st.session_state.demo_sessions >= 3:
        st.warning("This browser session reached its three-demo limit. Sign in to continue practicing.")
        return
    st.session_state.demo_sessions += 1
    analysis = {
        "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "REST APIs"],
        "seniority_level": "Mid-level", "years_of_experience": "3 years",
        "projects": ["Order Platform", "Inventory Sync", "Payments Adapter"],
    }
    opening = DEMO_TRANSCRIPT[0]["content"]
    engine = None
    demo_ai_enabled = False
    demo_ai_error = ""
    if os.getenv("GROQ_API_KEY", "").strip():
        try:
            with st.spinner("Preparing the live AI demo from the sample resume..."):
                groq = GroqService()
                engine = InterviewEngine(groq, DEMO_PROFILE["name"], DEMO_PROFILE["role"], analysis, DEMO_PROFILE["job_description"])
                engine._resume_text = DEMO_RESUME
                analysis = ResumeAnalysis.model_validate(engine.analyze_resume(DEMO_RESUME)).model_dump()
                engine.resume_analysis = analysis
                opening = engine.create_opening_question(5)
            demo_ai_enabled = True
        except Exception as exc:
            logger.exception("Live AI demo setup failed; using scripted demo")
            demo_ai_error = f"{type(exc).__name__}: {exc}"
    st.session_state.update({
        "phase": "interview", "is_demo": True,
        "demo_ai_enabled": demo_ai_enabled, "demo_ai_error": demo_ai_error,
        "candidate_name": DEMO_PROFILE["name"], "target_role": DEMO_PROFILE["role"],
        "job_description": DEMO_PROFILE["job_description"], "resume_text": DEMO_RESUME,
        "resume_analysis": analysis, "engine": engine, "demo_mode_toggle": "Text",
        "mode": "Text", "question_count": 5, "question_number": 1,
        "transcript": [{"role": "interviewer", "content": opening}],
        "messages": [{"role": "assistant", "content": opening}],
        "q_index": 0, "answered_count": 0, "total_questions": 5,
        "asked_questions": [opening],
        "answer_notes": [], "interview_errors": [],
        "pending_question": False, "question_fallback_notice": False,
        "video_turns": [], "video_end_requested": False,
        "video_session_id": uuid.uuid4().hex,
        "video_call_id": "", "video_last_event_fingerprint": "",
        "video_last_stt_capture_id": "", "video_stt_status": "idle",
        "video_stt_error": "", "video_answers": [], "listening_active": False,
        "video_stop_pending": False,
        "unverified_session": False, "report": None, "report_saved": False,
    })
    st.rerun()


def start_interview(name, role, description, resume_text, mode, question_count):
    if not name.strip() or not role.strip():
        st.error("Enter your name and target role to continue.")
        return
    if not resume_text:
        st.error("Upload a readable PDF or DOCX resume first.")
        return
    try:
        with st.spinner("Reading your resume and preparing the first question..."):
            engine = InterviewEngine(GroqService(), name.strip(), role.strip(), {}, description)
            engine._resume_text = resume_text
            analysis = ResumeAnalysis.model_validate(engine.analyze_resume(resume_text)).model_dump()
            engine.resume_analysis = analysis
            opening = engine.create_opening_question(question_count)
        st.session_state.update({
            "phase": "interview", "is_demo": False, "candidate_name": name.strip(),
            "target_role": role.strip(), "job_description": description,
            "resume_text": resume_text, "resume_analysis": analysis, "engine": engine,
            "mode": mode, "question_count": question_count, "question_number": 1,
            "transcript": [{"role": "interviewer", "content": opening}],
            "messages": [{"role": "assistant", "content": opening}],
            "q_index": 0, "answered_count": 0, "total_questions": question_count,
            "asked_questions": [opening], "answer_notes": [],
            "interview_errors": [], "pending_question": False,
            "question_fallback_notice": False, "report": None,
            "video_turns": [], "video_end_requested": False,
            "video_session_id": uuid.uuid4().hex,
            "video_call_id": "", "video_last_event_fingerprint": "",
            "video_last_stt_capture_id": "", "video_stt_status": "idle",
            "video_stt_error": "", "video_answers": [], "listening_active": False,
            "video_stop_pending": False,
            "unverified_session": False, "report_saved": False,
        })
        st.rerun()
    except Exception as exc:
        st.error(str(exc))


if landing_action == "landing":
    st.session_state.phase = "landing"
    st.rerun()
if st.session_state.phase == "landing" and landing_action in {"login", "demo", "start"}:
    if landing_action == "login":
        st.session_state.auth_return_to_setup = False
        st.session_state.phase = "auth"
    elif landing_action == "demo":
        begin_demo()
    elif landing_action == "start":
        if st.session_state.authenticated_user:
            st.session_state.phase = "setup"
        else:
            st.session_state.auth_return_to_setup = True
            st.session_state.phase = "auth"
    st.rerun()


def render_topbar():
    if st.session_state.phase == "landing":
        st.markdown("""
        <nav class="topbar">
          <a class="wordmark" href="#top"><span class="mark">M</span> MockFrame</a>
          <div class="anchor-links"><a href="#flow">Flow</a><a href="#modes">Modes</a><a href="#scoring">Scoring</a><a href="#auth-demo">Auth &amp; Demo</a><a href="#stack">Stack</a></div>
        </nav>
        """, unsafe_allow_html=True)
    else:
        left, middle, right = st.columns([3, 5, 2])
        with left:
            st.markdown('<div class="wordmark app-wordmark"><span class="mark">M</span> MockFrame</div>', unsafe_allow_html=True)
        with middle:
            if st.session_state.is_demo:
                st.markdown('<span class="demo-badge">DEMO SANDBOX</span>', unsafe_allow_html=True)
        with right:
            if st.session_state.authenticated_user and st.button("Log out", key="logout"):
                st.session_state.authenticated_user = ""
                st.session_state.phase = "landing"
                st.session_state.is_demo = False
                st.rerun()


def render_landing():
    with st.container(key="mf-container"):
        render_landing_content()


def render_landing_content():
    st.markdown('<div id="top"></div>', unsafe_allow_html=True)
    st.markdown(f'''<header class="mf-nav">
      <a class="mf-nav-brand" href="#top"><span class="mark">M</span><span>MockFrame</span></a>
      <nav class="mf-nav-links" aria-label="Main navigation"><a href="#flow">Flow</a><a href="#modes">Modes</a><a href="#scoring">Scoring</a><a href="#auth-demo">Auth &amp; Demo</a><a href="#stack">Stack</a></nav>
            <div class="mf-nav-actions"><a class="mf-action mf-action-secondary" href="?mf_action=login">Login</a><a class="mf-action mf-action-primary" href="?mf_action=demo">Try Free Demo</a><a class="mf-action mf-action-primary" href="?mf_action=start">Start Free Interview</a></div>
    </header>''', unsafe_allow_html=True)

    hero_left, hero_right = st.columns([1, 1], gap="large")
    with hero_left:
        st.markdown('<p class="eyebrow">RESUME-AWARE INTERVIEW PRACTICE · ZERO COST TO START</p>', unsafe_allow_html=True)
        st.markdown('<h1 class="hero-title">Make your next interview feel familiar.</h1>', unsafe_allow_html=True)
        st.markdown('<p class="hero-copy">Practice for the role you want with questions grounded in your resume, adaptive follow-ups, and a clear scorecard you can use to improve.</p>', unsafe_allow_html=True)
        st.markdown('<p class="stack-note"><b>One Python server.</b> Streamlit hosts the whole experience, Groq provides free-tier LLM inference, and Beyond Presence adds the optional video-avatar layer.</p>', unsafe_allow_html=True)
        st.markdown('''<div class="mf-hero-actions"><a class="mf-action mf-action-primary" href="?mf_action=start">Start Free Interview</a><a class="mf-action mf-action-secondary" href="?mf_action=demo">Explore the demo</a></div>''', unsafe_allow_html=True)
    with hero_right:
        st.markdown('<div class="preview-shell"><div class="preview-top"><span class="preview-label">INTERVIEW PREVIEW</span><span class="live-dot"></span><span class="preview-live">PRACTICE SESSION</span></div>', unsafe_allow_html=True)
        preview_mode = st.radio("Preview mode", ["Text", "Video Avatar"], horizontal=True, label_visibility="collapsed", key="preview_mode")
        if preview_mode == "Text":
            st.markdown('<div class="preview-question">“Walk me through the design choices behind your Order Platform and one trade-off you would revisit.”</div><div class="preview-response"><span class="speaker">CANDIDATE</span><br>“We used idempotency keys to make retries safe...”</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="avatar-preview"><div class="avatar-orbit">BP</div><div><b>Beyond Presence</b><p>Video avatar connection is configured per deployment. Text mode stays ready as a fallback.</p></div></div><div class="preview-question">“Tell me about a project where reliability mattered more than raw speed.”</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<section class="section-band" id="flow"><p class="eyebrow">FROM RESUME TO REHEARSAL</p><h2 class="section-title">Five steps. One focused practice session.</h2></section>', unsafe_allow_html=True)
    flow = [
        ("01", "Set the target", "Enter your name and target role. Add an optional job description to tune the interview to a specific opportunity."),
        ("02", "Bring your resume", "Upload a PDF or DOCX (up to 5 MB). Text is extracted in memory and shown back for review."),
        ("03", "Build role context", "Groq free-tier LLM reads skills, projects, achievements, experience, and potential gaps to tailor the questions."),
        ("04", "Choose your room", "Use fast Text Interview Mode or try Video Avatar Mode with Beyond Presence. A clear fallback is always available."),
        ("05", "Leave with a score", "Get an end-of-session score, rubric breakdown, strengths, improvements, question feedback, and downloadable reports."),
    ]
    for row in range(0, len(flow), 3):
        cols = st.columns(3)
        for col, item in zip(cols, flow[row:row + 3]):
            with col:
                st.markdown(f'<article class="step-item"><span class="step-number">{item[0]}</span><h3>{item[1]}</h3><p>{item[2]}</p></article>', unsafe_allow_html=True)

    st.markdown('<section class="section-band" id="modes"><p class="eyebrow">PICK YOUR FORMAT</p><h2 class="section-title">Two ways to get interview-ready.</h2></section>', unsafe_allow_html=True)
    text_col, video_col = st.columns(2, gap="large")
    with text_col:
        st.markdown('<article class="mode-panel"><span class="mode-index">01 / TEXT</span><h3>Text Interview Mode</h3><p>Fast Groq-powered Q&amp;A with resume-aware questions, follow-up probing, and a simple chat interface. Best for focused practice and low-bandwidth sessions.</p><ul><li>Adaptive multi-turn questions</li><li>Answer-by-answer transcript</li><li>Graceful Groq quota and API error messages</li></ul></article>', unsafe_allow_html=True)
    with video_col:
        embed_url, avatar_status = avatar_configuration()
        st.markdown(f'<article class="mode-panel"><span class="mode-index">02 / VIDEO AVATAR</span><h3>Beyond Presence</h3><p>Face-to-face simulation through the Beyond Presence embed layer. Video and microphone availability depend on your configured provider session.</p><div class="status-line"><span class="status-mark">{"READY TO CONNECT" if embed_url else "TEXT FALLBACK READY"}</span><span>{avatar_status}</span></div><ul><li>Provider URL configured via environment or Streamlit secrets</li><li>Camera and microphone permissions remain in your browser</li><li>Switch to Text mode without losing resume context</li></ul></article>', unsafe_allow_html=True)

    st.markdown('<section class="section-band" id="scoring"><p class="eyebrow">CLEAR, ACTIONABLE FEEDBACK</p><h2 class="section-title">See what is working. Know what to practice next.</h2></section>', unsafe_allow_html=True)
    score_left, score_right = st.columns([.82, 1.18], gap="large")
    with score_left:
        st.markdown('<div class="score-sample"><div class="score-sample-header"><span>SAMPLE SCORECARD</span><b>84 <small>/ 100</small></b></div>', unsafe_allow_html=True)
        for label, value in [("Technical Depth", 88), ("Resume Alignment", 86), ("Answer Structure", 82), ("Clarity & Pacing", 80)]:
            st.markdown(f'<div class="score-row"><div><span>{label}</span><b>{value}</b></div><div class="score-track"><i style="width:{value}%"></i></div></div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
    with score_right:
        st.markdown('<div class="feedback-columns"><div><h3>Strengths</h3><p>Clear project ownership</p><p>Specific technical trade-offs</p><p>Evidence-based verification</p></div><div><h3>Areas to improve</h3><p>Quantify production scale</p><p>Explain failure modes</p><p>Close with a concise summary</p></div></div><div class="download-preview">REPORT PREVIEW <span>Markdown + PDF downloads after your session</span></div>', unsafe_allow_html=True)

    st.markdown('<section class="section-band" id="auth-demo"><p class="eyebrow">PRACTICE YOUR WAY</p><h2 class="section-title">Accounts for progress. A sandbox for a quick look.</h2></section>', unsafe_allow_html=True)
    auth_cols = st.columns(2, gap="large")
    with auth_cols[0]:
        st.markdown('<article class="info-panel"><span class="mode-index">YOUR ACCOUNT</span><h3>Keep your practice organized</h3><p>Create an account with email and password to run interviews. Passwords are stored as salted scrypt hashes in local SQLite for development; the auth boundary is ready to move to an external database for production.</p><p>Interview history is currently local to the server. Future persistence can track score trends per user.</p></article>', unsafe_allow_html=True)
    with auth_cols[1]:
        st.markdown('<article class="info-panel demo-panel"><span class="demo-badge">DEMO SANDBOX</span><h3>Let HR test the real AI</h3><p>One click loads a sample candidate, parsed resume, and role context. When GROQ_API_KEY is configured, the demo runs live resume analysis, adaptive interview questions, answer evaluation, and scorecard generation. This uses your Groq quota and is capped at three demo launches and five questions each.</p><p>Without a key, the scripted flow remains available. HR can also test Beyond Presence when its embed URL is configured, or continue in Text mode.</p></article>', unsafe_allow_html=True)

    st.markdown('<section class="section-band" id="stack"><p class="eyebrow">BUILT FOR A SINGLE PROCESS</p><h2 class="section-title">Simple to run now. Ready to grow later.</h2></section>', unsafe_allow_html=True)
    st.markdown('<div class="architecture-grid"><article><b>Python + Streamlit</b><p>One server serves landing, auth, setup, interview, and scorecard. No Flask, FastAPI, Node, or separate static host.</p></article><article><b>Groq free-tier LLM</b><p>Resume analysis, adaptive questions, and scoring with exponential retry for rate limits and model fallback handling.</p></article><article><b>Beyond Presence</b><p>Optional avatar embed, with explicit connection status and clean text-mode fallback.</p></article><article><b>Resume + scoring engines</b><p>In-memory PDF/DOCX extraction, structured Pydantic validation, a weighted rubric, and Markdown/PDF export.</p></article><article><b>Privacy + session handling</b><p>Resume files are not written to disk. Login hashes and interview history use local SQLite in development.</p></article><article><b>Roadmap</b><p>Streamlit Community Cloud or one VPS; PostgreSQL/Supabase history; interviewer portal for transcripts, rubrics, calibration notes; startup key checks and provider hardening.</p></article></div>', unsafe_allow_html=True)
    st.markdown('''<footer class="landing-footer"><div class="landing-footer-inner"><span class="eyebrow">MOCKFRAME · PYTHON + GROQ + BEYOND PRESENCE</span><h2>Walk in prepared.</h2><p>One Streamlit server. A more deliberate way to practice.</p><div class="landing-footer-meta"><span>Resume-aware practice for focused hiring preparation</span><span>MockFrame · Interview practice platform</span></div></div></footer>''', unsafe_allow_html=True)
    st.stop()


def render_auth():
    with st.container(key="mf-auth-card"):
        st.markdown('''<header class="mf-auth-header"><a class="mf-auth-brand" href="?mf_action=landing"><span class="mark">M</span><span>MockFrame</span></a><a class="mf-auth-back" href="?mf_action=landing">← Back to landing</a></header>''', unsafe_allow_html=True)
        st.markdown('<p class="eyebrow mf-auth-eyebrow">YOUR PRACTICE, YOUR PACE</p><h1 class="mf-auth-title">Welcome to MockFrame</h1><p class="mf-auth-subtitle">Sign in to continue your interview practice.</p>', unsafe_allow_html=True)
        mode = st.segmented_control(
            "Account action",
            ["Log in", "Sign up"],
            default="Log in",
            label_visibility="collapsed",
            key="auth_mode",
        )
        if mode is None:
            mode = "Log in"
        with st.form("auth_form"):
            full_name = ""
            if mode == "Sign up":
                full_name = st.text_input("Full Name", placeholder="Alex Morgan", autocomplete="name")
            email = st.text_input("Email", placeholder="you@company.com", autocomplete="email")
            password = st.text_input(
                "Password",
                type="password",
                autocomplete="current-password" if mode == "Log in" else "new-password",
            )
            if mode == "Sign up":
                st.caption("Use at least 8 characters for your password.")
            submitted = st.form_submit_button("Log in" if mode == "Log in" else "Create account", type="primary", use_container_width=True)
        if submitted:
            if mode == "Sign up":
                if not full_name.strip():
                    st.error("Enter your full name to create an account.")
                else:
                    ok, message = create_user(email, password, full_name)
                    if ok:
                        st.session_state.authenticated_user = email.strip().lower()
                        st.success(message)
                        st.session_state.phase = "setup" if st.session_state.pop("auth_return_to_setup", False) else "landing"
                        st.rerun()
                    st.error(message)
            else:
                ok, message = verify_user(email, password)
                if ok:
                    st.session_state.authenticated_user = message
                    st.session_state.pop("auth_return_to_setup", None)
                    st.session_state.phase = "setup"
                    st.rerun()
                st.error(message)
        st.markdown('<div class="mf-auth-divider"><span>or</span></div>', unsafe_allow_html=True)
        with st.container(key="mf-auth-demo-action"):
            if st.button("Try Free Demo (Interviewer Sandbox)", key="auth_demo", use_container_width=True):
                begin_demo()


def render_setup():
    render_topbar()
    st.markdown('<p class="eyebrow">CANDIDATE SETUP</p><h1 class="page-title">Set the context for your interview.</h1>', unsafe_allow_html=True)
    if not st.session_state.authenticated_user:
        st.info("Sign in to start a full interview, or use Try Free Demo from the landing page.")
        if st.button("Go to login"):
            st.session_state.auth_return_to_setup = True
            st.session_state.phase = "auth"
            st.rerun()
        st.stop()
    left, right = st.columns([1.05, .95], gap="large")
    with left:
        name = st.text_input("Name", placeholder="Alex Morgan")
        role = st.text_input("Target role", placeholder="Backend Developer")
        description = st.text_area("Job description (optional)", height=120, placeholder="Paste role responsibilities and requirements")
        resume = st.file_uploader("Resume", type=["pdf", "docx"], help="PDF or DOCX, maximum 5 MB")
        mode = st.radio("Interview mode", ["Text", "Video Avatar — Beyond Presence"], horizontal=True)
        question_count = st.slider("Questions", min_value=5, max_value=10, value=10)
        extracted = ""
        if resume is not None:
            try:
                extracted = extract_resume_text(resume)
                st.session_state.resume_preview = extracted
            except Exception as exc:
                st.error(str(exc))
        if st.button("Start interview", type="primary", use_container_width=True):
            start_interview(name, role, description, extracted, "Video Avatar" if mode.startswith("Video") else "Text", question_count)
    with right:
        st.markdown('<div class="preview-shell"><span class="preview-label">EXTRACTED RESUME PREVIEW</span>', unsafe_allow_html=True)
        if extracted:
            st.caption(f"{len(extracted):,} characters extracted. Resume text is kept in session memory and not saved as a file.")
            st.text_area("Resume text", value=extracted[:6000], height=320, disabled=True, label_visibility="collapsed")
        else:
            st.info("Upload a PDF or DOCX to preview extracted text before starting.")
        st.markdown('</div>', unsafe_allow_html=True)
    if st.button("Return to landing"):
        st.session_state.phase = "landing"
        st.rerun()


def render_interview():
    render_topbar()
    demo = st.session_state.is_demo
    if demo:
        if st.session_state.pop("demo_force_text_mode", False):
            st.session_state.demo_mode_selection = "Text"
        selected_mode = st.radio(
            "Demo interview mode", ["Text", "Video Avatar — Beyond Presence"],
            horizontal=True, key="demo_mode_selection",
        )
        st.session_state.mode = "Video Avatar" if selected_mode.startswith("Video") else "Text"
        st.caption(f"DEMO SANDBOX · Session {st.session_state.demo_sessions} of 3 · Sample candidate: Maya Chen · 5-question cap")
        if st.session_state.demo_ai_enabled:
            st.info("Live AI demo: Groq analyzes the sample resume and provides adaptive questions, answer evaluation, and the final scorecard. This uses the configured Groq API quota.")
        else:
            st.warning("Scripted demo mode: live Groq is unavailable, so the interview uses local sample questions and scoring. Configure GROQ_API_KEY to let HR test the AI interviewer.")
            if st.session_state.demo_ai_error:
                with st.expander("Live AI setup diagnostics"):
                    st.code(st.session_state.demo_ai_error)
    if st.session_state.mode == "Video Avatar":
        embed_url, status = avatar_configuration()
        st.subheader("Video Avatar · Beyond Presence")
        st.caption(status)
        if embed_url:
            safe_url = html.escape(add_session_correlation(embed_url, st.session_state.video_session_id), quote=True)
            components.html(
                f'<iframe src="{safe_url}" title="Beyond Presence interview avatar" '
                'allow="camera; microphone; autoplay; encrypted-media" '
                'width="100%" height="500" style="border:0;background:#F5F5F4"></iframe>',
                height=510,
                scrolling=False,
            )
        else:
            st.warning("Beyond Presence is not configured for this deployment. Your resume context is intact; continue in Text mode.")
        st.caption(f"Video session ID: {st.session_state.video_session_id}")
        st.text_input("Beyond Presence call ID (optional)", key="video_call_id")
        st.markdown("#### Automatic transcript capture")
        poll_video_call_ended_transcript()
        st.caption("Browser speech recognition captures your answers only; the avatar's cross-origin conversation drawer is not read by this app.")
        speech_result = speech_capture_component(
            key="video_browser_speech_capture",
            session_id=st.session_state.video_session_id,
            listening_active=st.session_state.listening_active,
            video_answers=st.session_state.video_answers,
            default=None,
        )
        sync_browser_speech_result(speech_result)
        if speech_result and speech_result.get("status") in {"captured", "stopped", "error"}:
            if speech_result.get("status") == "captured":
                st.session_state.video_last_stt_capture_id = speech_result.get("capture_id", "")
                st.session_state.video_capture_notice = "Candidate speech buffered. The Beyond Presence question is unavailable unless its transcript arrives through the webhook."
            if st.session_state.get("video_end_requested"):
                finalize_speech_answers()
                if st.session_state.video_turns:
                    st.session_state.partial_session = len(st.session_state.video_turns) < st.session_state.question_count
                    st.session_state.phase = "scoring"
            st.rerun()
        if st.session_state.get("video_stt_status") == "unsupported":
            st.caption("This browser does not support Web Speech API. Automatic capture requires the configured webhook transcript service or switching to Text Mode.")
        elif st.session_state.get("video_stt_error"):
            st.error(f"Speech recognition error: {st.session_state.video_stt_error}.")
        elif st.session_state.listening_active:
            st.success("Microphone capture is active. It will reconnect after short browser recognition sessions.")
        for answer in st.session_state.video_answers:
            if answer.get("text"):
                st.caption("Speech buffer: " + answer["text"])
        if st.session_state.get("video_turns"):
            st.caption(f"Captured: {len(st.session_state.video_turns)} turns · planned: {st.session_state.question_count}")
            if st.session_state.get("video_capture_notice"):
                st.info(st.session_state.video_capture_notice)
        if st.session_state.get("video_end_requested") and st.session_state.get("video_stop_pending"):
            st.info("Stopping microphone capture and saving the last buffered answer...")
        if st.session_state.get("video_end_requested") and not st.session_state.get("video_turns") and not st.session_state.get("video_stop_pending"):
            transcript_api_configured = bool(os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_URL", "").strip())
            if transcript_api_configured:
                st.info("No turns have reached Streamlit yet. The app is polling the configured HTTPS transcript store; use the unverified estimate or continue in Text Mode.")
            else:
                st.info("No transcript source is configured or no answers were captured. The iframe keeps its conversation private from Streamlit; use the unverified resume/role estimate or continue in Text Mode.")
            fallback_actions = st.columns(2)
            if fallback_actions[0].button("Score from Resume & Role (Unverified)", key="video_unverified_score", type="primary", use_container_width=True):
                st.session_state.unverified_session = True
                st.session_state.partial_session = True
                st.session_state.phase = "scoring"
                st.rerun()
            if fallback_actions[1].button("Continue in Text Mode", key="video_no_capture_text", use_container_width=True):
                if demo:
                    st.session_state.demo_force_text_mode = True
                else:
                    st.session_state.mode = "Text"
                st.session_state.video_end_requested = False
                st.rerun()
        video_actions = st.columns(2)
        with video_actions[0]:
            if st.button("End & Score Interview", key="video_end_score", type="primary", use_container_width=True):
                was_listening = st.session_state.listening_active
                st.session_state.listening_active = False
                st.session_state.video_end_requested = True
                if st.session_state.get("video_turns"):
                    st.session_state.partial_session = len(st.session_state.video_turns) < st.session_state.question_count
                    st.session_state.phase = "scoring"
                elif was_listening:
                    st.session_state.video_stop_pending = True
                elif not was_listening and finalize_speech_answers():
                    st.session_state.partial_session = len(st.session_state.video_turns) < st.session_state.question_count
                    st.session_state.phase = "scoring"
                elif os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_URL", "").strip():
                    st.info("Waiting for the configured call_ended transcript. This page will sync it automatically.")
                else:
                    st.session_state.video_end_requested = True
                st.rerun()
        with video_actions[1]:
            if st.button("Continue in Text Mode", key="video_continue_text", use_container_width=True):
                if demo:
                    st.session_state.demo_force_text_mode = True
                else:
                    st.session_state.mode = "Text"
                st.rerun()

    left, right = st.columns([.72, .28], gap="large")
    with right:
        if st.session_state.mode == "Video Avatar":
            parsed_count = len(st.session_state.get("video_turns", []))
            st.metric("Captured turns", parsed_count)
            st.caption(f"Planned questions: {st.session_state.question_count}")
            if parsed_count:
                st.progress(min(parsed_count / st.session_state.question_count, 1.0))
        else:
            answered_count = st.session_state.get("answered_count", st.session_state.q_index)
            total_questions = st.session_state.get("total_questions", st.session_state.question_count)
            current_question = min(answered_count + 1, total_questions)
            st.metric("Question", f"{current_question} / {total_questions}")
            st.progress(min(answered_count / total_questions, 1.0))
        st.write(f"**Role:** {st.session_state.target_role}")
        with st.expander("Resume insights"):
            analysis = st.session_state.resume_analysis
            st.write("**Skills:** " + ", ".join(analysis.get("skills", [])))
            st.write("**Experience:** " + str(analysis.get("years_of_experience", "Not specified")))
            st.write("**Projects:** " + ", ".join(analysis.get("projects", [])))
    with left:
        st.markdown('<h2 class="section-title compact">Interview</h2>', unsafe_allow_html=True)
        if st.session_state.mode == "Video Avatar":
            st.markdown("**Captured video turns**")
            if st.session_state.get("video_turns"):
                for index, turn in enumerate(st.session_state.video_turns, start=1):
                    with st.expander(f"Turn {index}: {turn['question']}", expanded=index == len(st.session_state.video_turns)):
                        st.write("**Candidate answer**")
                        st.write(turn["answer"])
            else:
                st.info("No answers have been captured yet. Start browser speech capture or configure the call-ended transcript service.")
        else:
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.write(message["content"])
        pending = st.session_state.get("pending_question", False)
        if st.session_state.get("question_fallback_notice"):
            st.warning("Groq did not return a usable follow-up, so a resume-aware question is being used. You can continue or retry.")
        if (pending or st.session_state.get("question_fallback_notice")) and (not demo or st.session_state.demo_ai_enabled) and st.button("Retry next question", key="retry_question"):
            try:
                replacing_fallback = bool(st.session_state.get("question_fallback_notice"))
                if replacing_fallback:
                    st.session_state.messages.pop()
                    st.session_state.transcript.pop()
                    st.session_state.asked_questions.pop()
                question = st.session_state.engine.next_question(
                    st.session_state.messages,
                    st.session_state.q_index + 1,
                    st.session_state.asked_questions,
                )
                st.session_state.messages.append({"role": "assistant", "content": question})
                st.session_state.transcript.append({"role": "interviewer", "content": question})
                st.session_state.asked_questions.append(question)
                st.session_state.pending_question = False
                st.session_state.question_fallback_notice = bool(
                    getattr(st.session_state.engine, "last_question_diagnostics", {}).get("fallback_triggered")
                )
                st.rerun()
            except Exception as exc:
                logger.exception("Question retry failed")
                st.session_state.interview_errors.append(f"Question generation failed: {diagnostic_error(exc)}")
        answer = st.chat_input("Type your answer", disabled=pending) if st.session_state.mode != "Video Avatar" else None
        if answer:
            current_question_text = st.session_state.asked_questions[-1]
            st.session_state.messages.append({"role": "user", "content": answer})
            st.session_state.q_index += 1
            st.session_state.answered_count = st.session_state.q_index
            st.session_state.transcript.append({"role": "candidate", "content": answer})
            if demo and not st.session_state.demo_ai_enabled:
                st.session_state.answer_notes.append({
                    "score": 75,
                    "what_worked": "The answer directly addressed the prompt and contributed relevant project context.",
                    "improve": "Add a specific implementation choice and measurable result.",
                })
            else:
                try:
                    note = st.session_state.engine.evaluate_answer(current_question_text, answer)
                    st.session_state.answer_notes.append(note)
                    if getattr(st.session_state.engine, "last_answer_diagnostics", {}).get("fallback_triggered"):
                        st.session_state.answer_fallback_notice = True
                        st.session_state.interview_errors.append("Answer evaluation used the deterministic local rubric after Groq retries.")
                except Exception as exc:
                    logger.exception("Answer evaluation failed")
                    st.session_state.interview_errors.append(f"Answer evaluation failed: {diagnostic_error(exc)}")
                    from src.services.scoring import deterministic_answer_note
                    st.session_state.answer_notes.append(deterministic_answer_note(current_question_text, answer, st.session_state.resume_analysis))
                    st.session_state.answer_fallback_notice = True
            if st.session_state.answered_count >= total_questions:
                st.session_state.partial_session = False
                st.session_state.phase = "scoring"
                st.rerun()
            if demo and not st.session_state.demo_ai_enabled:
                previous = answer.strip().replace("\n", " ")[:100]
                prompt_angles = [
                    f"You mentioned ‘{previous}’. Which implementation or security edge case did you account for, and how did you test it?",
                    f"Building on ‘{previous}’, what data-model or indexing decision mattered most, and what trade-off did it create?",
                    f"You described ‘{previous}’. How would that design change at ten times the current scale?",
                    f"Given ‘{previous}’, what would you improve first and which metric would prove it worked?",
                ]
                question = prompt_angles[min(st.session_state.q_index - 1, len(prompt_angles) - 1)]
            else:
                try:
                    question = st.session_state.engine.next_question(
                        st.session_state.messages,
                        st.session_state.q_index + 1,
                        st.session_state.asked_questions,
                    )
                except Exception as exc:
                    logger.exception("Question generation failed")
                    st.session_state.interview_errors.append(f"Question generation failed: {diagnostic_error(exc)}")
                    st.session_state.pending_question = True
                    st.session_state.question_fallback_notice = True
                    st.rerun()
            diagnostics = getattr(st.session_state.engine, "last_question_diagnostics", {})
            if diagnostics.get("fallback_triggered"):
                st.session_state.question_fallback_notice = True
            st.session_state.messages.append({"role": "assistant", "content": question})
            st.session_state.transcript.append({"role": "interviewer", "content": question})
            st.session_state.asked_questions.append(question)
            st.session_state.question_number = st.session_state.q_index + 1
            st.session_state.pending_question = False
            st.rerun()

        if st.session_state.mode != "Video Avatar" and st.button("End & Score Interview", key="text_end_score", type="primary"):
            st.session_state.partial_session = st.session_state.q_index < st.session_state.question_count
            st.session_state.phase = "scoring"
            st.rerun()

    if demo:
        show_diagnostics = st.checkbox("Show demo diagnostics", value=False, key="show_demo_diagnostics")
    else:
        show_diagnostics = True
    if show_diagnostics:
        with st.expander("Interview status and diagnostics", expanded=bool(st.session_state.interview_errors)):
            st.write(f"Answered: {st.session_state.q_index} / {st.session_state.question_count}")
            st.write(f"Questions tracked for duplicate prevention: {len(st.session_state.asked_questions)}")
            service_diagnostics = getattr(getattr(st.session_state.get("engine"), "groq", None), "last_request_diagnostics", {})
            question_diagnostics = getattr(st.session_state.get("engine"), "last_question_diagnostics", {})
            st.write({
                "status_code": service_diagnostics.get("status_code"),
                "model": service_diagnostics.get("model"),
                "finish_reason": service_diagnostics.get("finish_reason"),
                "retry_count": question_diagnostics.get("retry_count", service_diagnostics.get("retry_count", 0)),
                "fallback_triggered": question_diagnostics.get("fallback_triggered", False),
            })
            if st.session_state.interview_errors:
                for error in st.session_state.interview_errors[-8:]:
                    st.error(error)
            else:
                st.success("No interview API or schema errors recorded.")


def render_scoring():
    render_topbar()
    is_video = st.session_state.mode == "Video Avatar"
    if is_video and st.session_state.get("unverified_session"):
        st.session_state.report = build_unverified_resume_scorecard(
            st.session_state.candidate_name,
            st.session_state.target_role,
            st.session_state.resume_analysis,
        )
        st.session_state.phase = "report"
        st.rerun()
    if st.session_state.is_demo and not st.session_state.demo_ai_enabled and not is_video:
        st.session_state.report = deterministic_scorecard(
            st.session_state.messages,
            st.session_state.resume_analysis,
            st.session_state.answer_notes,
            st.session_state.get("partial_session", False),
        )
        st.session_state.report["used_fallback"] = False
        st.session_state.report["sample_report"] = True
        st.session_state.phase = "report"
        st.rerun()
    if not st.session_state.get("report"):
        try:
            with st.spinner("Scoring your interview against the rubric..."):
                score_messages = st.session_state.messages
                if is_video:
                    score_messages, _ = video_turns_to_conversation(st.session_state.get("video_turns", []))
                try:
                    groq = GroqService()
                    if is_video:
                        report, scoring_error = build_video_scorecard(
                            groq, st.session_state.candidate_name, st.session_state.target_role,
                            st.session_state.resume_analysis, st.session_state.get("video_turns", []),
                            st.session_state.answer_notes, st.session_state.get("partial_session", False),
                        )
                    else:
                        report, scoring_error = build_scorecard(
                            groq, st.session_state.candidate_name, st.session_state.target_role,
                            st.session_state.resume_analysis, score_messages,
                            st.session_state.answer_notes, st.session_state.get("partial_session", False),
                        )
                    st.session_state.groq_scoring_diagnostics = dict(groq.last_request_diagnostics)
                except Exception as exc:
                    logger.exception("Groq scorecard unavailable; using deterministic rubric")
                    scoring_error = f"{type(exc).__name__}: {exc}"
                    report = deterministic_scorecard(
                        score_messages, st.session_state.resume_analysis,
                        st.session_state.answer_notes, st.session_state.get("partial_session", False),
                    )
            st.session_state.report = report
            st.session_state.scoring_error = scoring_error
            st.session_state.phase = "report"
            st.rerun()
        except Exception as exc:
            logger.exception("Scorecard generation failed")
            st.error(str(exc))
            if st.button("Retry scoring", type="primary"):
                st.rerun()
            if st.button("Return to interview"):
                st.session_state.phase = "interview"
                st.rerun()


def render_report():
    render_topbar()
    report = st.session_state.report
    if (
        st.session_state.mode == "Video Avatar"
        and st.session_state.authenticated_user
        and not st.session_state.get("report_saved")
    ):
        try:
            save_interview(
                st.session_state.candidate_name,
                st.session_state.target_role,
                st.session_state.mode,
                report,
                st.session_state.transcript,
                st.session_state.authenticated_user,
            )
            st.session_state.report_saved = True
        except Exception as exc:
            logger.exception("Video scorecard could not be saved to history")
            st.warning(f"Scorecard generated, but automatic history save failed: {diagnostic_error(exc)}")
    st.markdown('<p class="eyebrow">SESSION COMPLETE</p>', unsafe_allow_html=True)
    st.title(f"Scorecard · {st.session_state.candidate_name}")
    if st.session_state.get("answer_fallback_notice"):
        st.info("Your answers were saved. At least one per-answer evaluation used the deterministic local rubric after Groq retries.")
    if report.get("verification_label"):
        st.warning(report["verification_label"])
    with st.expander("Interview status and diagnostics"):
        groq_diagnostics = st.session_state.get("groq_scoring_diagnostics", {})
        question_diagnostics = getattr(st.session_state.get("engine"), "last_question_diagnostics", {})
        st.write({
            "model": groq_diagnostics.get("model"),
            "finish_reason": groq_diagnostics.get("finish_reason"),
            "retry_count": groq_diagnostics.get("retry_count", 0),
            "fallback_triggered": question_diagnostics.get("fallback_triggered", False),
            "answer_fallback_triggered": st.session_state.get("answer_fallback_notice", False),
        })
    if report.get("partial_session"):
        qualifier = " · Unverified self-review" if st.session_state.get("unverified_session") else ""
        st.warning(f"Partial Session{qualifier} · scored {st.session_state.q_index} of {st.session_state.question_count} planned answers.")
    if report.get("used_fallback"):
        st.warning("Groq scoring was unavailable. This report uses the deterministic local rubric and should be treated as an estimate.")
        if st.session_state.get("scoring_error"):
            with st.expander("Scoring API diagnostics"):
                st.code(st.session_state.scoring_error)
    if st.session_state.is_demo:
        st.caption("Live AI demo report · DEMO SANDBOX" if st.session_state.demo_ai_enabled else "Scripted sample report · DEMO SANDBOX")
    st.metric(report.get("overall_label", "Overall score"), f"{report['overall_score']} / 100")
    for label, score in [
        ("Technical Depth", report["category_scores"]["technical_depth"]),
        ("Resume Alignment", report["category_scores"]["resume_alignment"]),
        ("Answer Structure", report["category_scores"]["answer_structure"]),
        ("Clarity & Communication", report["category_scores"]["clarity_communication"]),
    ]:
        st.markdown(f'<div class="rubric-row"><div><span>{label}</span><b>{score}/100</b></div><div class="score-track"><i style="width:{score}%"></i></div></div>', unsafe_allow_html=True)
    positives, gaps = st.columns(2)
    with positives:
        st.subheader("Strengths")
        for item in report["strengths"]:
            st.success(item)
    with gaps:
        st.subheader("Gaps / Areas to Improve")
        for item in report["gaps"]:
            st.warning(item)
    st.subheader("Next Study Actions")
    for action in report["next_study_actions"]:
        st.write(f"- {action}")
    if report.get("per_question_breakdown"):
        with st.expander("Per-question breakdown", expanded=True):
            for index, item in enumerate(report["per_question_breakdown"], start=1):
                st.markdown(f"**{index}. {item['question']} · {item['score']}/100**")
                st.write("**Your answer:** " + item["user_answer_summary"])
                st.write("**What worked:** " + item["what_worked"])
                st.write("**Concrete improvement:** " + item["concrete_improvement"])
                st.caption("Stronger sample: " + item["stronger_sample_answer"])
    markdown_lines = [
        f"# Interview Scorecard: {st.session_state.candidate_name}",
        f"Target role: {st.session_state.target_role}",
        f"Overall score: {report['overall_score']}/100",
        f"Session: {'Partial' if report.get('partial_session') else 'Complete'}",
        "", "## Category scores",
    ]
    markdown_lines.extend(f"- {label}: {value}/100" for label, value in [
        ("Technical Depth", report["category_scores"]["technical_depth"]),
        ("Resume Alignment", report["category_scores"]["resume_alignment"]),
        ("Answer Structure", report["category_scores"]["answer_structure"]),
        ("Clarity & Communication", report["category_scores"]["clarity_communication"]),
    ])
    markdown_lines += ["", "## Strengths", *[f"- {item}" for item in report["strengths"]], "", "## Gaps", *[f"- {item}" for item in report["gaps"]], "", "## Next study actions", *[f"- {item}" for item in report["next_study_actions"]]]
    for item in report["per_question_breakdown"]:
        markdown_lines += ["", f"### {item['question']} ({item['score']}/100)", f"Answer summary: {item['user_answer_summary']}", f"What worked: {item['what_worked']}", f"Improvement: {item['concrete_improvement']}", f"Stronger sample: {item['stronger_sample_answer']}"]
    downloads = st.columns(2)
    downloads[0].download_button("Download Report (Markdown)", "\n".join(markdown_lines), "interview_report.md", "text/markdown", use_container_width=True)
    downloads[1].download_button("Download Report (JSON)", __import__("json").dumps(report, indent=2), "interview_report.json", "application/json", use_container_width=True)
    if st.session_state.authenticated_user and not st.session_state.get("report_saved"):
        if st.button("Save to User History", type="primary"):
            save_interview(st.session_state.candidate_name, st.session_state.target_role, st.session_state.mode, report, st.session_state.transcript, st.session_state.authenticated_user)
            st.session_state.report_saved = True
            st.success("Scorecard saved to your user history.")
    elif st.session_state.get("report_saved"):
        st.success("Scorecard saved to your user history.")
    if st.button("Run another interview", type="primary"):
        st.session_state.phase = "setup" if st.session_state.authenticated_user else "landing"
        st.session_state.is_demo = False
        st.session_state.report = None
        st.session_state.report_saved = False
        st.rerun()


phase = st.session_state.phase
if phase == "landing":
    render_landing()
elif phase == "auth":
    render_auth()
elif phase == "setup":
    render_setup()
elif phase == "interview":
    render_interview()
elif phase == "scoring":
    render_scoring()
elif phase == "report":
    render_report()
else:
    st.session_state.phase = "landing"
    st.rerun()

if st.session_state.phase not in ("landing", "auth") and st.session_state.authenticated_user:
    with st.sidebar:
        st.caption(f"Signed in as {st.session_state.authenticated_user}")
        st.subheader("Recent interviews")
        for item in list_interviews(user_email=st.session_state.authenticated_user)[:8]:
            st.write(f"{item['candidate_name']} · {item['overall_score']}/100")
            st.caption(f"{item['target_role']} · {item['created_at']}")
