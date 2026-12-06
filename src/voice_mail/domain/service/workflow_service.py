"""
워크플로우 엔진 Port: application 계층이 "메일 처리 시작 / 진행 기록 조회"를 요청할 때 쓰는 약속

- 구현(Adapter)은 infrastructure/langgraph/engine.py의 VoiceMailEngine
- domain은 LangGraph·PostgreSQL을 모른다 → 표준 라이브러리와 domain만 import (DIP)
- HITL 재개(resume)는 4-②에서 Port와 engine에 같이 추가할 예정
"""
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable
from voice_mail.domain.enums import MailStatus


@dataclass(frozen=True)
class WorkflowExecutionResult:
    """워크플로우 실행 결과를 담아 application 서비스로 전달하는 도메인 결과 객체

    frozen=True: 만든 뒤 값을 못 바꿈 → 서비스·router가 실수로 결과를 고칠 수 없음
    engine은 LangGraph snapshot을 이 객체로 "번역"해서 돌려준다 (LangGraph 타입이 밖으로 새지 않게)
    """
    thread_id: str
    status: MailStatus
    is_interrupted: bool                               # True면 human_review에서 멈춘 상태
    draft_subject: str | None = None                   # FAILED면 None (초안을 못 만듦)
    draft_body: str | None = None
    quality_score: int | None = None
    warnings: list[str] = field(default_factory=list)  # list 기본값은 default_factory로 (객체 공유 방지)
    fatal_error: str | None = None
    send_status: str | None = None
    interrupt_payload: dict[str, Any] | None = None    # human_review의 interrupt({...}) 값 → 검토 페이지용


@runtime_checkable
class VoiceMailWorkflowEngine(Protocol):
    async def run(
        self,
        thread_id: str,
        audio_path: str,
        sender_name: str,
        sender_title: str | None,
        sender_team: str | None,
    ) -> WorkflowExecutionResult: ...

    async def get_history(self, thread_id: str) -> list[dict]: ...
    async def get_review(self, thread_id: str) -> dict: ...
    async def save_edits(self, thread_id: str, recipient_email: str, draft_subject: str, draft_body: str) -> None: ...
    async def resume(self, thread_id: str, decision: dict) -> WorkflowExecutionResult: ...
