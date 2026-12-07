<a id="readme-top"></a>

<p align="right"><a href="README.md">한국어</a> | <strong>English</strong></p>

<!-- PROJECT SHIELDS -->
![Status](https://img.shields.io/badge/status-WIP%20(v1)-orange)
![Python](https://img.shields.io/badge/python-3.13+-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

<!-- PROJECT TITLE -->
<br />
<div align="center">
  <h3 align="center">🎙️ voice-to-mail-agent</h3>

  <p align="center">
    Voice memo → business email agent with LangGraph self-correction and human-in-the-loop approval.
    <br />
    <a href="#usage"><strong>Usage »</strong></a>
    ·
    <a href="#roadmap"><strong>Roadmap »</strong></a>
  </p>
</div>

> 🚧 **Work in progress.** The v1 flow runs end to end: record in the browser → draft → self-correction → Slack review link → edit & approve → real Gmail delivery. Sections marked _(planned)_ describe the intended design, not finished features.

<!-- SCREENSHOT -->
<div align="center">
  <img src="docs/images/record-page.png" alt="Record page: microphone button, 00:07 timer, audio preview, and a green result box with quality score 5 and an Open review page button" width="900" />
  <p><em>Record page after a memo was sent: the draft is ready and the review link is also posted to Slack. (Real template, sample data.)</em></p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#workflow">Workflow</a></li>
        <li><a href="#architecture">Architecture</a></li>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#design-decisions">Design Decisions</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->
## About The Project

Record a short voice memo like _"Tell Manager Kim the report is due Friday"_, and the agent turns it into a polished business email.

- 🎙️ **Record in the browser**: a `/record` page records a memo with the microphone (`MediaRecorder`, webm) or takes a `.wav` / `.webm` / `.mp3` file, then starts the agent.
- 🎧 **Audio-in**: sends the audio directly to a multimodal chat model (`init_chat_model`) for a verbatim transcript, then extracts the recipient, subject, and body from that transcript alone (two calls).
- 📇 **Contact sync**: matches the recipient against the address book and registers new contacts automatically.
- 🔁 **Self-correction**: a critic node scores the draft (1–5) for formality, clarity, and deadlines; low-scoring drafts are refined (up to 2 times).
- 🙋 **Human-in-the-loop**: before sending, the graph pauses (`interrupt`) and a review link is posted to Slack. The reviewer edits the draft on a web page and approves it; the graph resumes from the PostgreSQL checkpoint.
- 🔔 **Callback node**: problems are reported to the user without crashing the run. Fatal ones end the run with a clear message; others become warnings while the flow continues.
- 📤 **Real sending**: on approval the email goes out through Gmail SMTP (app password). A console sender is the default, and a guessed recipient address is never sent to.
- 💾 **Persistence**: graph state is saved to PostgreSQL with `AsyncPostgresSaver` and served through a FastAPI REST API.
- 🌐 **Bilingual (KO ↔ EN)** _(planned, v2)_: speak in Korean, send in English, with language-specific critic rules.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

### Workflow

```
[START]
   ▼
[1. process_audio]   ① transcript (audio only)  ② recipient · draft (transcript text only)
   ▼
[2. sync_contacts]   match address book · register new contacts
   ▼
[3. critique_draft] ◀──────────┐   formality · clarity · deadline (1–5)
   │                           │
   ├─ score ≤ 3 (max 2 loops) ──▶ [4. refine_draft]
   │
   └─ score ≥ 4 or 2 loops reached
   ▼
[human_review] ⏸ interrupt   Slack gets a review link → web page: edit the draft & approve
   │  (graph resumes from the PostgreSQL checkpoint)
   ├─ approve (with edits) ──▶ [5. send_email]   Gmail SMTP (or console) · skips a guessed email ──▶ [END]
   └─ reject ────────────────▶ [END]

 ⚠️ fatal problem at any step (e.g. silent audio) ──▶ [notify] tells the user ──▶ [END]
 ⚠️ non-fatal problems (guessed email, quality below threshold, Slack failure)
    are recorded as warnings and shown to the user — the flow keeps going
```

### Architecture

Layered (DDD-style) structure. Dependencies point inward: `presentation → application → domain ← infrastructure`.

```
src/
├── main.py                  # FastAPI app entry
├── wiring/                  # dependency assembly
├── shared/
│   ├── core/                # config, exceptions, logger
│   └── infra/               # database (AsyncPostgresSaver), LLM client
└── voice_mail/
    ├── presentation/        # FastAPI routers, schemas, Jinja2 templates (record, review)
    ├── application/         # use-case services
    ├── domain/              # VoiceMailState, contacts, rules
    │   └── service/         # ports (Protocol): workflow engine, notifier, mail sender
    └── infrastructure/
        ├── langgraph/       # nodes & workflow graph
        ├── contacts/        # address book repository
        ├── mail/            # mail senders: console, Gmail SMTP
        └── slack/           # review-link notifier (Incoming Webhook)
```

### Built With

| Area                | Stack                                          |
| ------------------- | ---------------------------------------------- |
| Agent Orchestration | LangGraph, LangChain Core                      |
| Model               | `init_chat_model` (Gemini 3.5 Flash, audio-in) |
| Backend & Serving   | FastAPI, Uvicorn, Pydantic                     |
| Frontend            | Jinja2 (record page, review & approval page), `MediaRecorder` |
| Notification        | Slack Incoming Webhook                         |
| Mail                | Gmail SMTP (`smtplib` + `asyncio.to_thread`, app password) |
| State Persistence   | PostgreSQL (`AsyncPostgresSaver`)              |
| Observability       | Langfuse (LLM tracing, optional)               |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- GETTING STARTED -->
## Getting Started

> ⚠️ The address book uses a PostgreSQL `contacts` table. Its setup script is not in the repo yet _(planned)_.

### Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- Gemini API key from [Google AI Studio](https://aistudio.google.com/) (free daily quota)
- Slack Incoming Webhook URL (for review links)
- _(optional, for real sending)_ a Gmail account with 2-Step Verification and an [app password](https://myaccount.google.com/apppasswords)
- _(optional)_ [Langfuse](https://langfuse.com/) (self-hosted or Cloud) + API keys

### Installation

1. Clone the repo
   ```sh
   git clone https://github.com/mjlee0914/voice-to-mail-agent.git
   cd voice-to-mail-agent
   ```
2. Install dependencies
   ```sh
   uv sync
   ```
3. Create `.env` from the example and fill in your keys
   ```sh
   cp .env.example .env
   ```
   | Key | What |
   | --- | --- |
   | `GOOGLE_API_KEY`, `LLM_MODEL` | Gemini key and model |
   | `DATABASE_URL` | PostgreSQL (checkpoints + contacts) |
   | `SLACK_WEBHOOK_URL`, `APP_BASE_URL` | where the review link is posted, and the base of that link |
   | `SENDER_NAME`, `SENDER_TEAM`, `SENDER_TITLE` | the signature on the email (until there is a login) |
   | `MAIL_BACKEND` | `console` (default: print only) or `gmail` (really send) |
   | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | needed only when `MAIL_BACKEND=gmail` |
4. Run the server from `src/` (sample audio paths are relative to it)
   ```sh
   cd src
   uv run uvicorn main:app --reload --port 8000
   ```
5. Open http://localhost:8000/v1/voice-mail/record and record a memo

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- USAGE -->
## Usage

| Method | Endpoint                              | Description                                                         |
| ------ | ------------------------------------- | ------------------------------------------------------------------- |
| `GET`  | `/v1/voice-mail/record`               | Record page: record with the microphone or pick a file              |
| `POST` | `/v1/voice-mail/record`               | Upload audio (`multipart/form-data`) + `thread_id`; same as `/process` after saving the file |
| `POST` | `/v1/voice-mail/process`              | Run the graph for a voice file path + `thread_id`; stops at review and sends the Slack link |
| `GET`  | `/v1/voice-mail/{thread_id}/review`   | Review page (Jinja2): the current draft in editable fields          |
| `POST` | `/v1/voice-mail/{thread_id}/edits`    | Save edits only; the graph stays paused (come back and approve later) |
| `POST` | `/v1/voice-mail/{thread_id}/approval` | Approve & send (current field values) or reject → resumes the graph |
| `GET`  | `/v1/voice-mail/{thread_id}/history`  | Checkpoint history: each step's next node, quality score and loop count |

<div align="center">
  <img src="docs/images/record-page.png" alt="Record page with the draft-ready result and review link" width="900" />
  <p><em>1. Record page (<a href="src/voice_mail/presentation/templates/record.html">Jinja2 template</a>): record or pick a file, then <strong>Make email draft</strong>. When the draft is ready, the review link appears here and in Slack.</em></p>
  <img src="docs/images/review-page.png" alt="Review page: callback warning, editable recipient email, subject and body, Reject / Revert / Save edits / Approve &amp; send buttons, voice analysis and self-correction history" width="900" />
  <p><em>2. Review page (<a href="src/voice_mail/presentation/templates/review.html">Jinja2 template</a>, rendered with sample data). Opened from the Slack link. Buttons: Reject · Revert · Save edits · Approve &amp; send.</em></p>
  <img src="docs/images/review-confirm.png" alt="Confirmation dialog before sending: recipient, email, subject, guessed-email warning" width="900" />
  <p><em>3. Approve &amp; send asks once more before sending, and warns if the guessed email was left unchanged.</em></p>
  <img src="docs/images/review-sent.png" alt="Review page after sending: read-only fields and a green banner saying 발송 완료 (sent) to the recipient" width="900" />
  <p><em>4. After approval the mail goes out through Gmail SMTP and the page becomes read-only with the delivery result.</em></p>
</div>

_Screenshots are the real templates rendered with sample data (fake names, <code>example.com</code> addresses). A demo GIF will be added later._

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ROADMAP -->
## Roadmap

- [ ] **v1** — Core requirements
  - [x] Audio-in & entity extraction
  - [x] Contact sync
  - [x] Self-correction loop (conditional edge)
  - [x] `AsyncPostgresSaver` + FastAPI API
  - [x] Callback node (report problems without stopping)
  - [x] Human-in-the-loop: Slack review link → edit & approve on a Jinja2 page
  - [x] Record in the browser (`/record`)
  - [x] Real email sending (Gmail SMTP) after approval, guessed emails blocked
  - [x] Split transcription and drafting into two calls (stops invented transcripts)
  - [ ] Status shows `SENT` even when sending was skipped or failed — derive it from `send_status`
  - [ ] Contacts table setup script, tests
- [ ] **v2** — Evidence & differentiation
  - [ ] KO ↔ EN translation
  - [ ] Measure self-correction effect (before / after scores)
  - [ ] Critic reliability check
  - [ ] Streaming progress (SSE)
- [ ] **v3** — Production-ready
  - [ ] Login instead of `.env` sender settings; HTTPS deployment (needed for the microphone)
  - [ ] Docker Compose, GitHub Actions CI
- [ ] **v4** — Advanced
  - [ ] Parallel recipients (`Send` API), long-term memory (`Store`)
  - [ ] AWS deployment

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- DESIGN DECISIONS -->
## Design Decisions

| Decision | Why |
| --- | --- |
| **Gemini Flash** for audio-in (instead of the brief's OpenAI audio model) | Tutor instruction (Gemini 3.5 Flash via Google AI Studio, free daily quota). `init_chat_model` keeps the graph provider-agnostic, so the model is just `LLM_MODEL` in `.env`. |
| **Switched from 3.8 Flash back to 3.5 Flash** | I first chose the newer 3.8 Flash, but the audio spike hung. To isolate the cause I (1) listed models: the ID and key were valid, (2) sent a text-only prompt to 3.8: `504 DEADLINE_EXCEEDED` after ~60 s, so audio was not the problem, (3) sent the same prompt to 3.5: answered. The SDK silently retries 504s, which made it look like a freeze. Swapping the model was a one-line `.env` change. |
| **Self-correction is the core** | The critic ⇄ refine loop is what turns a rough voice memo into a sendable email, so it gets the most attention. |
| **HITL via a Slack link, not Slack buttons** | Buttons inside Slack need Slack App Interactivity and a public URL (e.g. ngrok). A link to our own Jinja2 page needs only an Incoming Webhook, and the click goes straight to FastAPI. |
| **Reviewer edits the draft directly** | The human is the final authority: the edited subject/body is passed back with `Command(resume=...)` and overwrites the draft in state. |
| **Four buttons: Reject · Revert · Save edits · Approve & send** | One combined "approve with edits" button felt risky (accidental send while editing). *Save* keeps the graph paused and stores edits in the checkpoint (`aupdate_state`) so the reviewer can come back later. *Revert* resets the fields to the last saved state. |
| **Approve sends the current field values, plus a confirmation step** | Unsaved edits are never lost, and approving does not depend on *Save* having worked. A final "Send this email?" check shows recipient, email, and subject (with the guessed-email warning) because sending cannot be undone. |
| **`POST /process` returns while waiting for review** | Differs from the brief ("run the whole pipeline at once") because HITL was added; the approval endpoint runs the rest. |
| **Slack is sent from the application service, not inside the interrupt node** | On resume, the node that called `interrupt()` runs again from the top, so a side effect inside it would happen twice. |
| **Callback node: fatal vs. warning** | Only problems that make the rest meaningless (e.g. silent audio) end the run; everything else is recorded and shown, so a review can still happen. |
| **Recording page posts the file; the server names it** | The upload is saved as a random `uuid` name with only the original extension kept, so a crafted filename (`../../x`) cannot write outside `data/uploads/`. Uploads are git-ignored. |
| **Gmail via SMTP + app password, not the Gmail API** | For one sender account, SMTP needs no OAuth consent screen or token refresh. `smtplib` is in the standard library, so no new dependency. |
| **`smtplib` runs in `asyncio.to_thread`** | `smtplib` blocks while it waits for Gmail. Inside an async server that would freeze every other request, so the call is handed to a worker thread and awaited. |
| **`MailSender` port with console and Gmail adapters** | Same pattern as the Slack notifier: the node only knows `send()`. `MAIL_BACKEND` picks the adapter; any value other than `gmail` (even a typo) falls back to console, so mail never goes out by accident. |
| **A guessed address is never sent to** | When the recipient is not in the address book, the email is a placeholder. `send_email` refuses it unless the reviewer typed a real address. The placeholder is one constant shared by the node that sets it and the node that checks it. |
| **Transcription and drafting are two separate calls** | At first one call took the audio plus the email template and returned transcript, entities, and draft together. A memo asking Justin for lunch suggestions came back as an email to a team lead about a health check. Sending the same audio with only a short transcription instruction got the content right, so **the template was pulling the transcript toward "sentences that fit the form"**. The critic only compares against the transcript, so a wrong input still scores full marks. Now call ① sends audio plus a transcribe-only instruction (no structured output), and call ② drafts from that text alone. An empty transcript skips call ②. The cost: a normal memo now uses two calls instead of one. Foreign names can still be misheard; the reviewer fixes them on the review page. |
| **Send failures return `False` instead of raising** | A Gmail outage records `send_status: 발송 실패` (send failed) and ends the run normally. Only the error type is logged, never the message, which could contain credentials. |

_More decisions (translation strategy, language-specific critic rules) will be added in v2._

<!-- LICENSE -->
## License

_TBD_

<!-- CONTACT -->
## Contact

Myungji Lee — [@mjlee0914](https://github.com/mjlee0914)

Project Link: [https://github.com/mjlee0914/voice-to-mail-agent](https://github.com/mjlee0914/voice-to-mail-agent)

<!-- ACKNOWLEDGMENTS -->
## Acknowledgments

- Teamsparta KANT AX bootcamp — mini project brief
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

<p align="right">(<a href="#readme-top">back to top</a>)</p>
