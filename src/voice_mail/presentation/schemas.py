"""API 요청/응답 DTO (pydantic) — 틀린 요청은 FastAPI가 422로 막아 줌"""
# HTTP 요청/응답 JSON
from typing import Any, Literal
from pydantic import BaseModel, Field

# POST /v1/voice-mail/process 요청 body
# 발신자는 서버가 get_current_user()로 채움(사용자가 입력하지 않음)
class ProcessRequest(BaseModel):
    thread_id: str = Field(min_length=2, description="세션 고유 식별자")
    audio_path: str = Field(
        description="오디오 파일 경로 (서버 실행 위치 src/ 기준)",
        examples=["../data/samples/ko_female_messy.wav"],  # Swagger "Try it out"에 미리 채워짐
    )

# POST /{thread_id}/edits 요청 body (수정 저장)
class EditsRequest(BaseModel):
    recipient_email: str
    draft_subject: str
    draft_body: str


# POST /{thread_id}/approval 요청 body (승인 또는 반려)
#   반려는 {"action": "reject"}만 옴 → 나머지 셋은 없어도 되게 (None 기본값)
class ApprovalRequest(BaseModel):
    action: Literal["approve", "reject"]      # 이 두 값 외에는 422
    recipient_email: str | None = None
    draft_subject: str | None = None
    draft_body: str | None = None


# process 응답의 data 부분 (WorkflowExecutionResult -> API 모양)
class MailWorkflowResponse(BaseModel):
    thread_id: str
    status: str # JSON에서는 enum이 없어서 문자열밖에 못나감
    is_interrupted: bool
    draft_subject: str | None = None
    draft_body: str | None = None
    quality_score: int | None = None
    warnings: list[str] = Field(default_factory=list)
    fatal_error: str | None = None
    send_status: str | None = None
    interrupt_payload: dict[str, Any] | None = None   
