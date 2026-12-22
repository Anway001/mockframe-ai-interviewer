# Product Requirements Document (PRD): AI Mock Interviewer Platform

**Document Version:** 1.1

**Status:** Draft

**Primary Tech Stack:** Python, Free-Tier LLMs (Groq), Beyond Presence (Video Avatar)

## 1. Executive Summary

The **AI Mock Interviewer** is a Python-based application designed to help job seekers practice for interviews tailored specifically to their target roles and resumes. By leveraging free, high-speed Large Language Models (LLMs) such as **Groq** and free video avatar integration (**Beyond Presence**), the platform provides an accessible, zero-cost-to-start, realistic interview experience in both **Text** and **Video** formats, culminating in a structured performance score and actionable feedback.

## 2. Goals & Objectives

* **Accessibility:** Keep operational costs at zero or near-zero by relying on Python, open-source libraries, and free-tier APIs (Groq, Beyond Presence).

* **Personalization:** Dynamically tailor interview questions based on the candidate's uploaded resume and target job role.

* **Flexibility:** Support both low-bandwidth **Text Interviews** and immersive **Video Avatar Interviews**.

* **Actionable Evaluation:** Provide an objective final score, breakdown by competency, and concrete improvement tips at the end of every session.

## 3. Target Audience

* Job seekers and students preparing for technical, behavioral, or domain-specific interviews.

* Bootcamps, universities, and career coaches looking for a free, customizable mock interview tool.

## 4. End-to-End User Flow

```
[1. Candidate Onboarding]
   └── Enter Full Name
   └── Enter Target Job Role (e.g., "Python Backend Developer")
            │
            ▼
[2. Resume Upload & Parsing]
   └── Upload Resume (PDF / DOCX)
   └── System extracts text & analyzes skills, experience, and projects via Groq LLM
            │
            ▼
[3. Interview Mode Selection]
   ├── Option A: Text Interview (Chat-based Q&A)
   └── Option B: Video Interview (AI Avatar via Beyond Presence + Audio/Text response)
            │
            ▼
[4. Interactive Interview Session]
   └── Dynamic multi-turn questioning (5–10 questions)
   └── Follow-up questions based on candidate answers
            │
            ▼
[5. Evaluation & Final Score]
   └── LLM scores responses against rubric
   └── Displays overall score, strengths, weaknesses, and sample better answers

```

## 5. Functional Requirements

### 5.1 Onboarding & Profile Input

* **Candidate Name:** Required text field to personalize the interviewer's greeting and final report.

* **Target Role:** Required text field (with optional job description paste area for future versions) used to set the interview difficulty and domain.

### 5.2 Resume Upload & Parsing

* **Supported Formats:** `.pdf` and `.docx` (max file size: 5 MB).

* **Extraction Engine:** Python libraries (`pypdf` / `pdfplumber` for PDFs, `python-docx` for Word documents).

* **AI Analysis:** Send extracted raw text to **Groq** to produce a structured JSON summary containing:

  * Key technical/soft skills

  * Years of experience / seniority level

  * Notable projects and achievements

  * Potential weak spots or gaps relative to the target role

### 5.3 Interview Mode Selection

* **Text Interview Mode:**

  * Clean chat interface (e.g., built with Streamlit).

  * Real-time streaming responses from the LLM.

* **Video Interview Mode:**

  * Displays an interactive AI interviewer avatar powered by **Beyond Presence** (free avatar/presence engine).

  * Text-to-Speech (TTS) converts the LLM's question into audio (e.g., `edge-tts` or `gTTS`, both free in Python).

  * Speech-to-Text (STT) captures the user's spoken answer (e.g., OpenAI `Whisper` running locally or Groq's free Whisper API endpoint).

### 5.4 Interview Engine & Questioning Logic

* **Session Length:** Configurable (default: 5–7 questions covering Introduction, Resume Deep-Dive, Role-Specific Technical/Domain, and Behavioral).

* **Adaptive Follow-ups:** If a candidate gives a vague or incomplete answer, the AI can ask one probing follow-up question before moving to the next topic.

* **State Management:** Maintain full conversation history in session state so the AI remembers earlier answers.

### 5.5 Scoring & Feedback Report

At the end of the interview, the LLM evaluates the full transcript and outputs a structured report:

* **Overall Score:** `0–100` numeric score.

* **Category Breakdown:**

  * Technical / Role Knowledge (40%)

  * Communication & Clarity (25%)

  * Relevance & Resume Alignment (20%)

  * Confidence / Problem-Solving Approach (15%)

* **Detailed Feedback:**

  * Top 3 Strengths

  * Top 3 Areas for Improvement

  * Question-by-question review with suggested ideal answers

* **Export:** Option to download the feedback report as Markdown or PDF.

## 6. Technical Architecture & Recommended Stack

| Layer | Technology / Library | Why Chosen | 
| ----- | ----- | ----- | 
| **Language** | Python 3.10+ | Core requirement; rich AI/ML ecosystem | 
| **UI Framework** | Streamlit or Gradio | Rapid prototyping of forms, file uploads, chat, and video components in pure Python | 
| **LLM Inference** | **Groq API** (`groq` Python SDK) | Free tier available, ultra-fast inference (supports Llama 3 / Mixtral models) | 
| **Resume Parsing** | `pypdf` / `python-docx` | Lightweight, reliable, completely free | 
| **Video Avatar** | **Beyond Presence** | Free avatar/presence solution as specified in project goals | 
| **Text-to-Speech (TTS)** | `edge-tts` (Free) | Natural-sounding voices with zero API cost | 
| **Speech-to-Text (STT)** | Groq Whisper API or local `faster-whisper` | Free transcription of user voice responses | 
| **Data Validation** | `pydantic` | Ensures strict JSON outputs for resume summaries and final scorecards | 

> **Clarification Note on Naming:** *Groq* (spelled G-R-O-Q) is the free-tier inference platform used here for open-weight models like Llama 3. Ensure `GROQ_API_KEY` is stored securely in a `.env` file using `python-dotenv`.

## 7. Non-Functional Requirements

* **Latency:** Text interview responses should begin streaming in `< 2 seconds` using Groq.

* **Privacy & Security:** Uploaded resumes must be processed in-memory or in temporary directories and deleted once the session ends. API keys must never be hardcoded.

* **Graceful Fallback:** If the Video Avatar (**Beyond Presence**) or microphone fails to initialize, the app must allow the user to seamlessly switch to **Text Interview Mode** without losing their parsed resume data.

* **Error Handling:** Handle Groq free-tier rate limits (`HTTP 429`) with exponential backoff and user-friendly retry messages.

## 8. Milestones & Roadmap

### Phase 1: MVP (Text Interview Core)

* \[ \] Set up Python environment, `python-dotenv`, and Groq API connection.

* \[ \] Build onboarding form (Name, Target Role, Resume Upload).

* \[ \] Implement PDF/DOCX parsing and structured JSON extraction.

* \[ \] Build multi-turn Text Interview chat and end-of-session Scoring Report.

### Phase 2: Audio & Video Avatar Integration

* \[ \] Integrate **Beyond Presence** for the video interviewer avatar.

* \[ \] Add free TTS (`edge-tts`) and STT (`Whisper`) pipelines.

* \[ \] Add mode switcher (Text vs. Video) with graceful fallback.

### Phase 3: Polish & Enhancements

* \[ \] Add downloadable PDF/Markdown report export.

* \[ \] Add optional Job Description (JD) input alongside Target Role.

* \[ \] Add interview history saved locally (SQLite).

## 9. Success Metrics

* **Completion Rate:** > 70% of users who upload a resume complete the full interview and view their final score.

* **Zero-Cost Operation:** 100% of MVP runs within Groq free-tier limits and free local Python libraries.

* **Evaluation Clarity:** Users receive a structured numeric score and actionable feedback in `< 5 seconds` after the final question.