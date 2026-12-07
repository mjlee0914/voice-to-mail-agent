<a id="readme-top"></a>

<p align="right"><strong>한국어</strong> | <a href="README.en.md">English</a></p>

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
    음성 메모를 비즈니스 이메일로 바꿔 주는 에이전트 — LangGraph Self-Correction · 사람 승인(HITL)
    <br />
    <a href="#사용법"><strong>사용법 »</strong></a>
    ·
    <a href="#로드맵"><strong>로드맵 »</strong></a>
  </p>
</div>

> 🚧 **개발 중입니다.** v1 흐름은 처음부터 끝까지 동작합니다: 브라우저 녹음 → 초안 → 자가수정 → Slack 검토 링크 → 수정 · 승인 → 실제 Gmail 발송. _(예정)_ 으로 표시된 부분은 완성된 기능이 아니라 설계 계획입니다.

<!-- SCREENSHOT -->
<div align="center">
  <img src="docs/images/record-page.png" alt="녹음 페이지: 마이크 버튼, 00:07 타이머, 미리듣기, 품질 점수 5점과 검토 페이지 열기 버튼이 있는 초록 결과 상자" width="900" />
  <p><em>음성 메모를 보낸 뒤의 녹음 페이지입니다. 초안이 준비되었고, 검토 링크는 Slack으로도 전송됩니다. (실제 템플릿, 예시 데이터)</em></p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>목차</summary>
  <ol>
    <li>
      <a href="#프로젝트-소개">프로젝트 소개</a>
      <ul>
        <li><a href="#워크플로우">워크플로우</a></li>
        <li><a href="#아키텍처">아키텍처</a></li>
        <li><a href="#기술-스택">기술 스택</a></li>
      </ul>
    </li>
    <li>
      <a href="#시작하기">시작하기</a>
      <ul>
        <li><a href="#사전-준비">사전 준비</a></li>
        <li><a href="#설치">설치</a></li>
      </ul>
    </li>
    <li><a href="#사용법">사용법</a></li>
    <li><a href="#로드맵">로드맵</a></li>
    <li><a href="#설계-결정과-이유">설계 결정과 이유</a></li>
    <li><a href="#라이선스">라이선스</a></li>
    <li><a href="#연락처">연락처</a></li>
    <li><a href="#참고">참고</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->
## 프로젝트 소개

_"김부장님한테 보고서 금요일까지 보내 달라고 메일 보내 줘"_ 처럼 짧은 음성 메모를 남기면, 에이전트가 격식을 갖춘 비즈니스 이메일로 다듬어 줍니다.

- 🎙️ **브라우저 녹음**: `/record` 페이지에서 마이크로 바로 녹음하거나(`MediaRecorder`, webm) `.wav` / `.webm` / `.mp3` 파일을 골라 에이전트를 시작합니다.
- 🎧 **Audio-in**: 오디오를 멀티모달 챗 모델(`init_chat_model`)에 직접 넣어 들은 그대로 받아 적고, 그 받아쓰기만 보고 수신자 · 제목 · 본문을 뽑습니다 (2단계 호출).
- 📇 **주소록 동기화**: 수신자를 주소록과 매칭하고, 없으면 새 연락처로 자동 등록합니다.
- 🔁 **Self-Correction**: Critic 노드가 격식 · 명확성 · 기한 포함 여부를 1~5점으로 채점하고, 점수가 낮으면 초안을 보완합니다 (최대 2회).
- 🙋 **Human-in-the-loop**: 발송 직전에 그래프가 멈추고(`interrupt`) Slack으로 검토 링크를 보냅니다. 검토자가 웹 페이지에서 초안을 직접 수정하고 승인하면, PostgreSQL 체크포인트에서 그래프가 이어서 실행됩니다.
- 🔔 **콜백 노드**: 문제가 생겨도 실행을 중단시키지 않고 사용자에게 알립니다. 치명적인 문제는 이유를 알린 뒤 종료하고, 나머지는 경고로 남긴 채 계속 진행합니다.
- 📤 **실제 발송**: 승인하면 Gmail SMTP(앱 비밀번호)로 메일을 보냅니다. 기본값은 콘솔 출력이며, 추정한 이메일 주소로는 절대 보내지 않습니다.
- 💾 **상태 저장**: `AsyncPostgresSaver`로 그래프 상태를 PostgreSQL에 저장하고, FastAPI REST API로 서빙합니다.
- 🌐 **한↔영 이중 언어** _(예정, v2)_: 한국어로 말해도 영어 메일을 보낼 수 있고, 언어별 Critic 기준을 적용합니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

### 워크플로우

```
[START]
   ▼
[1. process_audio]   ① 받아쓰기 (오디오만)  ② 수신자 식별 · 초안 구조화 (받아쓰기 글자만)
   ▼
[2. sync_contacts]   주소록 매칭 · 신규 연락처 자동 등록
   ▼
[3. critique_draft] ◀──────────┐   격식 · 명확성 · 기한 1~5점 채점
   │                           │
   ├─ 3점 이하 (최대 2회) ──▶ [4. refine_draft]
   │
   └─ 4점 이상 or 2회 도달
   ▼
[human_review] ⏸ interrupt   Slack으로 검토 링크 전송 → 웹 페이지에서 초안 수정 · 승인
   │  (PostgreSQL 체크포인트에서 그래프 재개)
   ├─ 승인 (수정 반영) ──▶ [5. send_email]   Gmail SMTP (또는 콘솔) · 추정 이메일은 발송 안 함 ──▶ [END]
   └─ 반려 ──────────────▶ [END]

 ⚠️ 어느 단계든 치명적 문제 (예: 무음 오디오) ──▶ [notify] 사용자에게 알림 ──▶ [END]
 ⚠️ 치명적이지 않은 문제 (추정 이메일, 품질 기준 미달, Slack 전송 실패)
    → 경고로 기록해 사용자에게 보여 주고, 흐름은 멈추지 않음
```

### 아키텍처

DDD 스타일의 4계층 구조입니다. 의존 방향은 안쪽을 향합니다: `presentation → application → domain ← infrastructure`

```
src/
├── main.py                  # FastAPI 앱 진입점
├── wiring/                  # 의존성 조립
├── shared/
│   ├── core/                # 설정, 예외, 로거
│   └── infra/               # DB (AsyncPostgresSaver), LLM 클라이언트
└── voice_mail/
    ├── presentation/        # FastAPI 라우터, 스키마, Jinja2 템플릿 (녹음, 검토)
    ├── application/         # 유스케이스 서비스
    ├── domain/              # VoiceMailState, 연락처, 규칙
    │   └── service/         # Port (Protocol): 워크플로우 엔진, 알림, 메일 발송
    └── infrastructure/
        ├── langgraph/       # 노드 · 워크플로우 그래프
        ├── contacts/        # 주소록 저장소
        ├── mail/            # 메일 발송: 콘솔, Gmail SMTP
        └── slack/           # 검토 링크 알림 (Incoming Webhook)
```

### 기술 스택

| 영역                | 기술                                           |
| ------------------- | ---------------------------------------------- |
| Agent Orchestration | LangGraph, LangChain Core                      |
| Model               | `init_chat_model` (Gemini 3.5 Flash Audio-in)  |
| Backend & Serving   | FastAPI, Uvicorn, Pydantic                     |
| Frontend            | Jinja2 (녹음 페이지, 초안 검토 · 승인 페이지), `MediaRecorder` |
| Notification        | Slack Incoming Webhook                         |
| Mail                | Gmail SMTP (`smtplib` + `asyncio.to_thread`, 앱 비밀번호) |
| State Persistence   | PostgreSQL (`AsyncPostgresSaver`)              |
| Observability       | Langfuse (LLM tracing, 선택)                   |

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- GETTING STARTED -->
## 시작하기

> ⚠️ 주소록은 PostgreSQL `contacts` 테이블을 사용합니다. 테이블 생성 스크립트는 아직 저장소에 없습니다 _(예정)_.

### 사전 준비

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- [Google AI Studio](https://aistudio.google.com/)에서 발급한 Gemini API 키 (하루 무료 쿼터)
- Slack Incoming Webhook URL (검토 링크 전송용)
- _(실제 발송 시)_ 2단계 인증을 켠 Gmail 계정과 [앱 비밀번호](https://myaccount.google.com/apppasswords)
- _(선택)_ [Langfuse](https://langfuse.com/) (self-hosted 또는 Cloud) + API 키

### 설치

1. 저장소 클론
   ```sh
   git clone https://github.com/mjlee0914/voice-to-mail-agent.git
   cd voice-to-mail-agent
   ```
2. 의존성 설치
   ```sh
   uv sync
   ```
3. 예시 파일로 `.env`를 만들고 키 입력
   ```sh
   cp .env.example .env
   ```
   | 키 | 용도 |
   | --- | --- |
   | `GOOGLE_API_KEY`, `LLM_MODEL` | Gemini 키와 모델 |
   | `DATABASE_URL` | PostgreSQL (체크포인트 + 주소록) |
   | `SLACK_WEBHOOK_URL`, `APP_BASE_URL` | 검토 링크를 보낼 곳과 링크 앞부분 주소 |
   | `SENDER_NAME`, `SENDER_TEAM`, `SENDER_TITLE` | 메일 서명 (로그인 기능 전까지) |
   | `MAIL_BACKEND` | `console` (기본값: 출력만) 또는 `gmail` (실제 발송) |
   | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | `MAIL_BACKEND=gmail`일 때만 필요 |
4. `src/`에서 서버 실행 (샘플 오디오 경로가 `src/` 기준입니다)
   ```sh
   cd src
   uv run uvicorn main:app --reload --port 8000
   ```
5. http://localhost:8000/v1/voice-mail/record 를 열고 음성 메모 녹음

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- USAGE -->
## 사용법

| Method | Endpoint                              | 설명                                                        |
| ------ | ------------------------------------- | ----------------------------------------------------------- |
| `GET`  | `/v1/voice-mail/record`               | 녹음 페이지: 마이크로 녹음하거나 파일 선택                  |
| `POST` | `/v1/voice-mail/record`               | 오디오 업로드(`multipart/form-data`) + `thread_id` → 파일 저장 후 `/process`와 같은 흐름 |
| `POST` | `/v1/voice-mail/process`              | 음성 파일 경로 + `thread_id`로 실행 → 검토 대기에서 멈추고 Slack 링크 전송 |
| `GET`  | `/v1/voice-mail/{thread_id}/review`   | 검토 페이지 (Jinja2): 현재 초안을 수정 가능한 입력칸으로 표시 |
| `POST` | `/v1/voice-mail/{thread_id}/edits`    | 수정 내용만 저장. 그래프는 멈춘 채 유지 (나중에 다시 와서 승인) |
| `POST` | `/v1/voice-mail/{thread_id}/approval` | 승인하고 발송(현재 입력값 사용) 또는 반려 → 그래프 재개      |
| `GET`  | `/v1/voice-mail/{thread_id}/history`  | 체크포인트 이력: 단계별 다음 노드 · 품질 점수 · 루프 횟수   |

<div align="center">
  <img src="docs/images/record-page.png" alt="초안 준비 결과와 검토 링크가 보이는 녹음 페이지" width="900" />
  <p><em>1. 녹음 페이지 (<a href="src/voice_mail/presentation/templates/record.html">Jinja2 템플릿</a>): 녹음하거나 파일을 고른 뒤 <strong>메일 초안 만들기</strong>를 누릅니다. 초안이 준비되면 검토 링크가 이 화면과 Slack에 함께 표시됩니다.</em></p>
  <img src="docs/images/review-page.png" alt="검토 페이지: 콜백 경고, 수정 가능한 받는 사람 이메일 · 제목 · 본문, 반려 · 되돌리기 · 수정 저장 · 승인하고 발송 버튼, 음성 분석 결과와 자가수정 이력" width="900" />
  <p><em>2. 검토 페이지 (<a href="src/voice_mail/presentation/templates/review.html">Jinja2 템플릿</a>, 예시 데이터로 렌더링). Slack 링크를 열면 나오는 화면입니다. 버튼: 반려 · 되돌리기 · 수정 저장 · 승인하고 발송.</em></p>
  <img src="docs/images/review-confirm.png" alt="발송 전 확인 창: 받는 사람, 이메일, 제목, 추정 이메일 경고" width="900" />
  <p><em>3. 승인하고 발송을 누르면 발송 전에 한 번 더 확인하고, 추정 이메일을 그대로 두면 경고합니다.</em></p>
  <img src="docs/images/review-sent.png" alt="발송 후 검토 페이지: 읽기 전용 입력칸과 받는 사람에게 발송 완료라는 초록 안내" width="900" />
  <p><em>4. 승인하면 Gmail SMTP로 발송되고, 페이지는 발송 결과와 함께 읽기 전용으로 바뀝니다.</em></p>
</div>

_스크린샷은 실제 템플릿을 예시 데이터(가짜 이름, <code>example.com</code> 주소)로 렌더링한 것입니다. 데모 GIF는 추후 추가할 예정입니다._

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- ROADMAP -->
## 로드맵

- [ ] **v1** — 발제 필수 조건
  - [x] Audio-in · 엔티티 추출
  - [x] 주소록 동기화
  - [x] Self-Correction 루프 (조건부 엣지)
  - [x] `AsyncPostgresSaver` + FastAPI API
  - [x] 콜백 노드 (멈추지 않고 문제 알리기)
  - [x] Human-in-the-loop: Slack 검토 링크 → Jinja2 페이지에서 수정 · 승인
  - [x] 브라우저 녹음 (`/record`)
  - [x] 승인 후 실제 메일 발송 (Gmail SMTP), 추정 이메일 차단
  - [x] 받아쓰기와 초안 작성을 두 번의 호출로 분리 (받아쓰기 지어내기 방지)
  - [ ] 발송을 건너뛰거나 실패해도 상태가 `SENT`로 표시되는 문제 → `send_status`로 판단하도록 수정
  - [ ] 주소록 테이블 생성 스크립트, 테스트
- [ ] **v2** — 증명 + 차별화
  - [ ] 한↔영 번역
  - [ ] Self-Correction 효과 측정 (루프 전 / 후 점수)
  - [ ] Critic 신뢰도 검증
  - [ ] 진행 상태 스트리밍 (SSE)
- [ ] **v3** — 실서비스화
  - [ ] `.env` 발신자 설정 대신 로그인, HTTPS 배포 (마이크 사용에 필요)
  - [ ] Docker Compose, GitHub Actions CI
- [ ] **v4** — 심화
  - [ ] 병렬 수신자 처리 (`Send` API), 장기 기억 (`Store`)
  - [ ] AWS 배포

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- DESIGN DECISIONS -->
## 설계 결정과 이유

| 결정 | 이유 |
| --- | --- |
| 오디오 입력에 **Gemini Flash** 사용 (발제의 OpenAI 오디오 모델 대신) | 튜터님 안내에 따라 Gemini 3.5 Flash(Google AI Studio, 하루 무료 쿼터)를 사용합니다. `init_chat_model` 덕분에 그래프는 provider에 묶이지 않으며, 모델은 `.env`의 `LLM_MODEL` 한 줄로 바꿀 수 있습니다. |
| **3.8 Flash → 3.5 Flash로 되돌림** | 처음에는 더 새로운 3.8 Flash를 선택했지만 오디오 스파이크가 멈췄습니다. 원인을 좁히기 위해 (1) 모델 목록을 조회해 ID와 키가 정상임을 확인했고, (2) 3.8에 텍스트만 보냈더니 약 60초 후 `504 DEADLINE_EXCEEDED`가 발생해 오디오 문제가 아님을 확인했으며, (3) 3.5에 같은 텍스트를 보내 정상 응답을 받았습니다. SDK가 504를 조용히 재시도하여 멈춘 것처럼 보였던 것입니다. 모델 교체는 `.env` 한 줄로 끝났습니다. |
| **자가수정이 핵심** | 거친 음성 메모를 보낼 수 있는 메일로 만드는 것이 critic ⇄ refine 루프이므로, 가장 많은 공을 들였습니다. |
| **HITL은 Slack 버튼이 아니라 링크로** | Slack 안의 버튼은 Slack App Interactivity와 외부 주소(ngrok 등)가 필요합니다. 자체 Jinja2 페이지 링크는 Incoming Webhook만 있으면 되고, 클릭이 FastAPI로 바로 들어옵니다. |
| **검토자가 초안을 직접 수정** | 최종 결정권은 사람에게 있습니다. 수정한 제목 · 본문을 `Command(resume=...)`로 넘겨 state의 초안을 덮어씁니다. |
| **버튼 4개: 반려 · 되돌리기 · 수정 저장 · 승인하고 발송** | "수정 내용으로 승인" 버튼 하나만 두면 수정 중 실수로 발송될 위험이 있었습니다. *수정 저장*은 그래프를 멈춘 채로 수정본만 checkpoint에 저장하여(`aupdate_state`) 나중에 다시 와서 승인할 수 있게 합니다. *되돌리기*는 입력칸을 마지막 저장 상태로 되돌립니다. |
| **승인은 현재 입력값으로 + 발송 전 확인** | 저장하지 않은 수정도 잃지 않으며, 승인이 *수정 저장*의 성공 여부에 의존하지 않습니다. 발송은 되돌릴 수 없으므로, 받는 사람 · 이메일 · 제목(추정 이메일 경고 포함)을 한 번 더 보여 주고 확인을 받습니다. |
| **`POST /process`는 검토 대기 상태로 응답** | HITL이 추가되어 발제("전체를 한 번에 실행")와 달라졌습니다. 나머지 단계는 승인 API가 실행합니다. |
| **Slack 전송은 interrupt 노드 안이 아니라 application 서비스에서** | 재개할 때 `interrupt()`를 호출한 노드가 처음부터 다시 실행되므로, 노드 안에 부수효과를 두면 두 번 일어납니다. |
| **콜백 노드: 치명적 문제 vs 경고** | 이후 단계가 의미 없어지는 문제(예: 무음 오디오)만 실행을 종료하고, 나머지는 기록 · 표시만 하여 검토 단계까지는 진행할 수 있게 합니다. |
| **녹음 페이지는 파일을 올리고, 이름은 서버가 정함** | 업로드 파일은 원래 확장자만 남기고 랜덤 `uuid` 이름으로 저장합니다. 조작된 파일 이름(`../../x`)으로 `data/uploads/` 밖에 파일을 쓸 수 없습니다. 업로드 폴더는 git에서 제외합니다. |
| **Gmail API가 아니라 SMTP + 앱 비밀번호** | 보내는 계정이 하나라면 SMTP는 OAuth 동의 화면이나 토큰 갱신이 필요 없습니다. `smtplib`은 표준 라이브러리이므로 의존성도 늘어나지 않습니다. |
| **`smtplib`은 `asyncio.to_thread`에서 실행** | `smtplib`은 Gmail 응답을 기다리는 동안 멈춰 있습니다. async 서버에서 그대로 호출하면 다른 요청까지 모두 멈추므로, 작업 스레드에 맡기고 `await`로 결과만 기다립니다. |
| **`MailSender` Port + 콘솔 · Gmail 어댑터** | Slack 알림과 같은 패턴입니다. 노드는 `send()`만 알고 있습니다. `MAIL_BACKEND`로 어댑터를 선택하며, `gmail`이 아닌 값은 (오타라도) 콘솔로 처리되어 실수로 메일이 발송되지 않습니다. |
| **추정한 주소로는 절대 보내지 않음** | 주소록에 없는 수신자에게는 임시 주소가 들어갑니다. 검토자가 실제 주소로 고치지 않으면 `send_email`이 발송을 거부합니다. 임시 주소는 넣는 노드와 검사하는 노드가 하나의 상수를 공유합니다. |
| **받아쓰기와 초안 작성을 두 번의 호출로 분리** | 처음에는 오디오와 메일 템플릿을 한 번에 보내 받아쓰기 · 추출 · 초안을 함께 받았습니다. 그런데 "주스틴한테 점심 메뉴 추천해 달라고 해 줘"라는 녹음이 "팀장님께 검진 일정 확인" 메일로 바뀌었습니다. 같은 오디오를 짧은 받아쓰기 지시만으로 보내자 내용이 제대로 나와, **템플릿이 받아쓰기를 "양식에 어울리는 문장"으로 끌고 간 것**이 원인이었습니다. Critic도 받아쓰기와만 비교하므로 입력이 틀리면 만점을 줍니다. 그래서 ① 오디오 + 받아쓰기 지시만 보내고(구조화 출력 X), ② 그 글자만으로 초안을 만듭니다. 받아쓰기가 비어 있으면 ②는 호출하지 않습니다. 대신 정상 음성은 호출이 1회에서 2회로 늘어납니다. 외국 이름은 여전히 잘못 들을 수 있어 검토 화면에서 고칩니다. |
| **발송 실패는 예외 대신 `False`** | Gmail 장애가 발생해도 `send_status: 발송 실패`로 기록하고 실행은 정상 종료합니다. 에러 메시지에는 인증 정보가 섞일 수 있으므로 에러 타입만 로그에 남깁니다. |

_번역 방식, 언어별 Critic 기준 등의 결정은 v2에서 추가할 예정입니다._

<!-- LICENSE -->
## 라이선스

_미정_

<!-- CONTACT -->
## 연락처

이명지 — [@mjlee0914](https://github.com/mjlee0914)

프로젝트 링크: [https://github.com/mjlee0914/voice-to-mail-agent](https://github.com/mjlee0914/voice-to-mail-agent)

<!-- ACKNOWLEDGMENTS -->
## 참고

- 팀스파르타 KANT AX 부트캠프 — 미니프로젝트 발제
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>
