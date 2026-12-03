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
    음성 메모를 비즈니스 이메일로 바꿔주는 에이전트 — LangGraph Self-Correction · 한↔영 이중 언어
    <br />
    <a href="#사용법"><strong>사용법 »</strong></a>
    ·
    <a href="#로드맵"><strong>로드맵 »</strong></a>
  </p>
</div>

> 🚧 **개발 중입니다.** 이 README는 초안이에요. _(예정)_ 으로 표시된 부분은 완성된 기능이 아니라 설계 계획이에요.

<!-- SCREENSHOT -->
<div align="center">
  <img src="docs/images/ui-mockup.png" alt="UI 목업: 음성 업로드, 진행 상태, 품질 점수, 최종 메일, 주소록" width="900" />
  <p><em>UI 목업 (가짜 데이터로 만든 정적 HTML). 아직 에이전트와 연결되지 않았어요.</em></p>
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

- 🎧 **Audio-in**: 오디오를 멀티모달 챗 모델(`init_chat_model`)에 직접 넣어 전사 원문 · 수신자 · 제목 · 본문을 추출해요.
- 📇 **주소록 동기화**: 수신자를 주소록과 매칭하고, 없으면 새 연락처로 자동 등록해요.
- 🔁 **Self-Correction**: Critic 노드가 격식 · 명확성 · 기한 포함 여부를 1~5점으로 채점하고, 점수가 낮으면 초안을 보완해요 (최대 2회).
- 💾 **상태 저장**: `AsyncPostgresSaver`로 그래프 상태를 PostgreSQL에 저장하고, FastAPI REST API로 서빙해요.
- 🌐 **한↔영 이중 언어** _(예정)_: 한국어로 말해도 영어 메일을 보낼 수 있고, 언어별 Critic 기준을 적용해요.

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
[5. send_email]      로깅 · 발송 완료 기록
   ▼
[END]  (PostgreSQL에 최종 상태 스냅샷 저장)
```

### 아키텍처

DDD 스타일의 4계층 구조예요. 의존 방향은 안쪽을 향해요: `presentation → application → domain ← infrastructure`

```
src/
├── main.py                  # FastAPI 앱 진입점 (예정)
├── wiring/                  # 의존성 조립
├── shared/
│   ├── core/                # 설정, 예외, 로거
│   └── infra/               # DB (AsyncPostgresSaver), LLM 클라이언트
└── voice_mail/
    ├── presentation/        # FastAPI 라우터, 스키마, Jinja2 템플릿
    ├── application/         # 유스케이스 서비스
    ├── domain/              # VoiceMailState, 연락처, 규칙
    │   └── service/         # 인터페이스 (Protocol)
    └── infrastructure/
        ├── langgraph/       # 노드 · 워크플로우 그래프
        ├── contacts/        # 주소록 저장소
        └── mail/            # 메일 발송
```

### 기술 스택

| 영역                | 기술                                           |
| ------------------- | ---------------------------------------------- |
| Agent Orchestration | LangGraph, LangChain Core                      |
| Model               | `init_chat_model` (Gemini 3.5 Flash Audio-in)  |
| Backend & Serving   | FastAPI, Uvicorn, Pydantic                     |
| Frontend            | Jinja2                                         |
| State Persistence   | PostgreSQL (`AsyncPostgresSaver`)              |
| Observability       | Langfuse (LLM tracing)                         |

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- GETTING STARTED -->
## 시작하기

> ⚠️ 아래 설치 방법은 _(예정)_ 이에요. 실행 가능한 상태가 되면 업데이트할게요.

### 사전 준비

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- [Google AI Studio](https://aistudio.google.com/)에서 발급한 Gemini API 키 (하루 무료 쿼터)
- [Langfuse](https://langfuse.com/) (self-hosted 또는 Cloud) + API 키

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
4. 서버 실행
   ```sh
   uv run uvicorn main:app --reload --app-dir src
   ```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- USAGE -->
## 사용법

_(예정)_

| Method | Endpoint                             | 설명                                    |
| ------ | ------------------------------------ | --------------------------------------- |
| `POST` | `/v1/voice-mail/process`             | 음성 파일과 `thread_id`로 메일 생성     |
| `GET`  | `/v1/voice-mail/{thread_id}/history` | 실행 이력 · 최종 메일 · 갱신된 주소록   |

_데모 GIF와 스크린샷은 여기에 추가할 예정이에요._

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- ROADMAP -->
## 로드맵

- [ ] **v1** — 발제 필수 조건
  - [ ] Audio-in · 엔티티 추출
  - [ ] 주소록 동기화
  - [ ] Self-Correction 루프 (조건부 엣지)
  - [ ] `AsyncPostgresSaver` + FastAPI API
  - [ ] Jinja2 화면
  - [ ] 한↔영 번역
- [ ] **v2** — 증명 + 차별화
  - [ ] Self-Correction 효과 측정 (루프 전 / 후 점수)
  - [ ] Critic 신뢰도 검증
  - [ ] 진행 상태 스트리밍 (SSE), HITL 발송 승인
- [ ] **v3** — 실서비스화
  - [ ] 실제 메일 발송 (Gmail API / SMTP, 승인 후에만)
  - [ ] Docker Compose, GitHub Actions CI
- [ ] **v4** — 심화
  - [ ] 병렬 수신자 처리 (`Send` API), 장기 기억 (`Store`)
  - [ ] AWS 배포

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- DESIGN DECISIONS -->
## 설계 결정과 이유

_결정할 때마다 채워 나갈 예정이에요 (예: 번역 방식, 언어별 Critic 기준)._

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
