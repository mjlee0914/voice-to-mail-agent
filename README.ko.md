<a id="readme-top"></a>

<p align="right"><a href="README.md">English</a> | <strong>한국어</strong></p>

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
    음성 메모를 비즈니스 이메일로 바꿔주는 에이전트 — LangGraph Self-Correction · 사람 승인(HITL)
    <br />
    <a href="#사용법"><strong>사용법 »</strong></a>
    ·
    <a href="#로드맵"><strong>로드맵 »</strong></a>
  </p>
</div>

> 🚧 **개발 중입니다.** v1 흐름은 처음부터 끝까지 동작해요: 브라우저 녹음 → 초안 → 자가수정 → Slack 검토 링크 → 수정 · 승인 → 실제 Gmail 발송. _(예정)_ 으로 표시된 부분은 완성된 기능이 아니라 설계 계획이에요.

<!-- SCREENSHOT -->
<div align="center">
  <img src="docs/images/ui-mockup.png" alt="UI 목업: 음성 업로드, 진행 상태, 품질 점수, 최종 메일, 주소록" width="900" />
  <p><em>초기 UI 목업 (가짜 데이터로 만든 정적 HTML). 실제로 동작하는 화면은 <a href="#사용법">녹음 · 검토 페이지</a>예요.</em></p>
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

_"김부장님한테 보고서 금요일까지 보내달라고 메일 보내줘"_ 처럼 짧게 음성 메모를 남기면, 에이전트가 격식을 갖춘 비즈니스 이메일로 다듬어 줘요.

- 🎙️ **브라우저 녹음**: `/record` 페이지에서 마이크로 바로 녹음하거나(`MediaRecorder`, webm) `.wav` / `.webm` / `.mp3` 파일을 골라 에이전트를 시작해요.
- 🎧 **Audio-in**: 오디오를 멀티모달 챗 모델(`init_chat_model`)에 직접 넣어 전사 원문 · 수신자 · 제목 · 본문을 추출해요.
- 📇 **주소록 동기화**: 수신자를 주소록과 매칭하고, 없으면 새 연락처로 자동 등록해요.
- 🔁 **Self-Correction**: Critic 노드가 격식 · 명확성 · 기한 포함 여부를 1~5점으로 채점하고, 점수가 낮으면 초안을 보완해요 (최대 2회).
- 🙋 **Human-in-the-loop**: 발송 직전에 그래프가 멈추고(`interrupt`) Slack으로 검토 링크를 보내요. 검토자가 웹 페이지에서 초안을 직접 수정하고 승인하면, PostgreSQL 체크포인트에서 그래프가 이어서 실행돼요.
- 🔔 **콜백 노드**: 문제가 생겨도 실행을 죽이지 않고 사용자에게 알려요. 치명적인 문제는 이유를 알리고 끝내고, 나머지는 경고로 남긴 채 계속 진행해요.
- 📤 **실제 발송**: 승인하면 Gmail SMTP(앱 비밀번호)로 메일이 나가요. 기본값은 콘솔 출력이고, 추정한 이메일 주소로는 절대 보내지 않아요.
- 💾 **상태 저장**: `AsyncPostgresSaver`로 그래프 상태를 PostgreSQL에 저장하고, FastAPI REST API로 서빙해요.
- 🌐 **한↔영 이중 언어** _(예정, v2)_: 한국어로 말해도 영어 메일을 보낼 수 있고, 언어별 Critic 기준을 적용해요.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

### 워크플로우

```
[START]
   ▼
[1. process_audio]   음성 전사 · 수신자 식별 · 초안(제목, 본문) 구조화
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
    → 경고로 기록해 사용자에게 보여주고, 흐름은 멈추지 않음
```

### 아키텍처

DDD 스타일의 4계층 구조예요. 의존 방향은 안쪽을 향해요: `presentation → application → domain ← infrastructure`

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

> ⚠️ 주소록은 PostgreSQL `contacts` 테이블을 써요. 테이블 생성 스크립트는 아직 저장소에 없어요 _(예정)_.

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
4. `src/`에서 서버 실행 (샘플 오디오 경로가 `src/` 기준이에요)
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
  <img src="docs/images/review-page.png" alt="검토 페이지: 콜백 경고, 수정 가능한 받는 사람 이메일 · 제목 · 본문, 반려 · 되돌리기 · 수정 저장 · 승인하고 발송 버튼, 음성 분석 결과와 자가수정 이력" width="900" />
  <p><em>검토 페이지 (<a href="src/voice_mail/presentation/templates/review.html">Jinja2 템플릿</a>, 예시 데이터로 렌더링). Slack 링크를 열면 나오는 화면이에요. 버튼: 반려 · 되돌리기 · 수정 저장 · 승인하고 발송.</em></p>
  <img src="docs/images/review-confirm.png" alt="발송 전 확인 창: 받는 사람, 이메일, 제목, 추정 이메일 경고" width="900" />
  <p><em>승인하고 발송을 누르면 발송 전에 한 번 더 물어보고, 추정 이메일을 그대로 두면 경고해요.</em></p>
</div>

_데모 GIF와 스크린샷은 여기에 추가할 예정이에요._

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
  - [ ] 발송을 건너뛰거나 실패해도 상태가 `SENT`로 보임 → `send_status`로 판단하게 수정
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
| 오디오 입력에 **Gemini Flash** 사용 (발제의 OpenAI 오디오 모델 대신) | 튜터님 안내대로 Gemini 3.5 Flash (Google AI Studio, 하루 무료 쿼터). `init_chat_model` 덕분에 그래프는 provider에 묶이지 않고, 모델은 `.env`의 `LLM_MODEL` 한 줄이에요. |
| **3.8 Flash → 3.5 Flash로 되돌림** | 처음엔 더 새로운 3.8 Flash를 골랐지만 오디오 스파이크가 멈췄어요. 원인을 좁히려고 (1) 모델 목록 조회: ID와 키는 정상, (2) 3.8에 텍스트만 전송: 약 60초 후 `504 DEADLINE_EXCEEDED` → 오디오 문제가 아님, (3) 3.5에 같은 텍스트: 정상 응답. SDK가 504를 조용히 재시도해서 멈춘 것처럼 보였어요. 모델 교체는 `.env` 한 줄로 끝났어요. |
| **자가수정이 핵심** | 거친 음성 메모를 보낼 수 있는 메일로 만드는 게 critic ⇄ refine 루프라서, 가장 많은 공을 들여요. |
| **HITL은 Slack 버튼이 아니라 링크로** | Slack 안의 버튼은 Slack App Interactivity와 외부 주소(ngrok 등)가 필요해요. 우리 Jinja2 페이지 링크는 Incoming Webhook만 있으면 되고, 클릭이 FastAPI로 바로 들어와요. |
| **검토자가 초안을 직접 수정** | 최종 결정권은 사람에게 있어요. 수정한 제목 · 본문을 `Command(resume=...)`로 넘겨 state의 초안을 덮어써요. |
| **버튼 4개: 반려 · 되돌리기 · 수정 저장 · 승인하고 발송** | "수정 내용으로 승인" 버튼 하나는 고치는 중에 실수로 발송될 위험이 있었어요. *수정 저장*은 그래프를 멈춘 채로 수정본만 checkpoint에 저장해서(`aupdate_state`) 나중에 다시 와서 승인할 수 있게 해요. *되돌리기*는 입력칸을 마지막 저장 상태로 되돌려요. |
| **승인은 현재 입력값으로 + 발송 전 확인** | 저장하지 않은 수정도 잃지 않고, 승인이 *수정 저장*의 성공 여부에 의존하지 않아요. 발송은 되돌릴 수 없어서, 받는 사람 · 이메일 · 제목(추정 이메일 경고 포함)을 한 번 더 보여주고 확인받아요. |
| **`POST /process`는 검토 대기 상태로 응답** | HITL이 추가되어 발제("전체를 한 번에 실행")와 달라져요. 나머지는 승인 API가 실행해요. |
| **Slack 전송은 interrupt 노드 안이 아니라 application 서비스에서** | 재개할 때 `interrupt()`를 부른 노드가 처음부터 다시 실행되므로, 노드 안의 부수효과는 두 번 일어나요. |
| **콜백 노드: 치명적 문제 vs 경고** | 이후 단계가 의미 없어지는 문제(예: 무음 오디오)만 실행을 끝내고, 나머지는 기록 · 표시만 해서 검토까지는 갈 수 있게 해요. |
| **녹음 페이지는 파일을 올리고, 이름은 서버가 정함** | 업로드 파일은 원래 확장자만 남기고 랜덤 `uuid` 이름으로 저장해요. 조작된 파일 이름(`../../x`)으로 `data/uploads/` 밖에 쓸 수 없어요. 업로드 폴더는 git에서 제외해요. |
| **Gmail API가 아니라 SMTP + 앱 비밀번호** | 보내는 계정이 하나라면 SMTP는 OAuth 동의 화면이나 토큰 갱신이 필요 없어요. `smtplib`은 표준 라이브러리라 의존성도 늘지 않아요. |
| **`smtplib`은 `asyncio.to_thread`에서 실행** | `smtplib`은 Gmail 응답을 기다리는 동안 멈춰 있어요. async 서버에서 그대로 부르면 다른 요청까지 전부 멈추니까, 작업 스레드에 맡기고 `await`로 결과만 기다려요. |
| **`MailSender` Port + 콘솔 · Gmail 어댑터** | Slack 알림과 같은 패턴이에요. 노드는 `send()`만 알아요. `MAIL_BACKEND`로 어댑터를 고르고, `gmail`이 아닌 값은 (오타여도) 콘솔로 가서 실수로 메일이 나가지 않아요. |
| **추정한 주소로는 절대 보내지 않음** | 주소록에 없는 수신자는 임시 주소가 들어가요. 검토자가 진짜 주소로 고치지 않으면 `send_email`이 발송을 거부해요. 임시 주소는 넣는 노드와 검사하는 노드가 상수 하나를 같이 써요. |
| **발송 실패는 예외 대신 `False`** | Gmail 장애가 나도 `send_status: 발송 실패`로 기록하고 실행은 정상 종료해요. 에러 메시지에는 인증 정보가 섞일 수 있어서 에러 타입만 로그에 남겨요. |

_번역 방식, 언어별 Critic 기준 같은 결정은 v2에서 추가할게요._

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
