<a id="readme-top"></a>

<p align="right"><strong>English</strong> | <a href="README.ko.md">한국어</a></p>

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
    Voice memo → business email agent with LangGraph self-correction, bilingual (KO/EN).
    <br />
    <a href="#usage"><strong>Usage »</strong></a>
    ·
    <a href="#roadmap"><strong>Roadmap »</strong></a>
  </p>
</div>

> 🚧 **Work in progress.** This README is a draft. Sections marked _(planned)_ describe the intended design, not finished features.

<!-- SCREENSHOT -->
<div align="center">
  <img src="docs/images/ui-mockup.png" alt="UI mockup: voice upload, pipeline progress, critic scores, final email, and contacts" width="900" />
  <p><em>UI mockup (static HTML with fake data). Not connected to the agent yet.</em></p>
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

- 🎧 **Audio-in**: sends the audio directly to a multimodal chat model (`init_chat_model`) to get the transcript, recipient, subject, and body.
- 📇 **Contact sync**: matches the recipient against the address book and registers new contacts automatically.
- 🔁 **Self-correction**: a critic node scores the draft (1–5) for formality, clarity, and deadlines; low-scoring drafts are refined (up to 2 times).
- 💾 **Persistence**: graph state is saved to PostgreSQL with `AsyncPostgresSaver` and served through a FastAPI REST API.
- 🌐 **Bilingual (KO ↔ EN)** _(planned)_: speak in Korean, send in English, with language-specific critic rules.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

### Workflow

```
[START]
   ▼
[1. process_audio]   transcript · recipient · draft (subject, body)
   ▼
[2. sync_contacts]   match address book · register new contacts
   ▼
[3. critique_draft] ◀──────────┐   formality · clarity · deadline (1–5)
   │                           │
   ├─ score ≤ 3 (max 2 loops) ──▶ [4. refine_draft]
   │
   └─ score ≥ 4 or 2 loops reached
   ▼
[5. send_email]      log & record delivery
   ▼
[END]  (final state snapshot saved to PostgreSQL)
```

### Architecture

Layered (DDD-style) structure. Dependencies point inward: `presentation → application → domain ← infrastructure`.

```
src/
├── main.py                  # FastAPI app entry (planned)
├── wiring/                  # dependency assembly
├── shared/
│   ├── core/                # config, exceptions, logger
│   └── infra/               # database (AsyncPostgresSaver), LLM client
└── voice_mail/
    ├── presentation/        # FastAPI routers, schemas, Jinja2 templates
    ├── application/         # use-case services
    ├── domain/              # VoiceMailState, contacts, rules
    │   └── service/         # interfaces (Protocol)
    └── infrastructure/
        ├── langgraph/       # nodes & workflow graph
        ├── contacts/        # address book repository
        └── mail/            # email sender
```

### Built With

| Area                | Stack                                          |
| ------------------- | ---------------------------------------------- |
| Agent Orchestration | LangGraph, LangChain Core                      |
| Model               | `init_chat_model` (Gemini 3.5 Flash, audio-in) |
| Backend & Serving   | FastAPI, Uvicorn, Pydantic                     |
| Frontend            | Jinja2                                         |
| State Persistence   | PostgreSQL (`AsyncPostgresSaver`)              |
| Observability       | Langfuse (LLM tracing)                         |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- GETTING STARTED -->
## Getting Started

> ⚠️ Setup steps below are _(planned)_ and will be updated once the project is runnable.

### Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- Gemini API key from [Google AI Studio](https://aistudio.google.com/) (free daily quota)
- [Langfuse](https://langfuse.com/) (self-hosted or Cloud) + API keys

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
4. Run the server
   ```sh
   uv run uvicorn main:app --reload --app-dir src
   ```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- USAGE -->
## Usage

_(planned)_

| Method | Endpoint                             | Description                                              |
| ------ | ------------------------------------ | -------------------------------------------------------- |
| `POST` | `/v1/voice-mail/process`             | Process a voice file with a `thread_id`                  |
| `GET`  | `/v1/voice-mail/{thread_id}/history` | Execution history, final email, updated contacts         |

_Demo GIF and screenshots will be added here._

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ROADMAP -->
## Roadmap

- [ ] **v1** — Core requirements
  - [ ] Audio-in & entity extraction
  - [ ] Contact sync
  - [ ] Self-correction loop (conditional edge)
  - [ ] `AsyncPostgresSaver` + FastAPI API
  - [ ] Jinja2 UI
  - [ ] KO ↔ EN translation
- [ ] **v2** — Evidence & differentiation
  - [ ] Measure self-correction effect (before / after scores)
  - [ ] Critic reliability check
  - [ ] Streaming progress (SSE), human-in-the-loop approval
- [ ] **v3** — Production-ready
  - [ ] Real email sending (Gmail API / SMTP) with approval
  - [ ] Docker Compose, GitHub Actions CI
- [ ] **v4** — Advanced
  - [ ] Parallel recipients (`Send` API), long-term memory (`Store`)
  - [ ] AWS deployment

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- DESIGN DECISIONS -->
## Design Decisions

_To be filled in as decisions are made (e.g., translation strategy, language-specific critic rules)._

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
