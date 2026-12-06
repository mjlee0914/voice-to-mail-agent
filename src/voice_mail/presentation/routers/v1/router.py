"""
[Voice Mail REST API]
- POST /v1/voice-mail/process              → 201, 음성 → 메일 초안 (검토 대기에서 멈추거나 실패로 끝남)
- GET  /v1/voice-mail/{thread_id}/history  → 200, 체크포인트 기록 (최신 → 과거)
"""
from fastapi import APIRouter, Depends, status
from shared.core.schemas import APIResponse
from voice_mail.domain.service.workflow_service import WorkflowExecutionResult
from voice_mail.application.service import VoiceMailApplicationService
from voice_mail.presentation.dependencies import CurrentUser, get_current_user, provide_voice_mail_service
from voice_mail.presentation.schemas import MailWorkflowResponse, ProcessRequest

router = APIRouter(prefix="/v1/voice-mail", tags=["Voice Mail API"])


# 결과 객체(domain) → 응답 스키마(API) 변환
def _to_response(res: WorkflowExecutionResult) -> MailWorkflowResponse:
    return MailWorkflowResponse(
        thread_id=res.thread_id,
        status=res.status.value,
        is_interrupted=res.is_interrupted,
        draft_subject=res.draft_subject,
        draft_body=res.draft_body,
        quality_score=res.quality_score,
        warnings=res.warnings,
        fatal_error=res.fatal_error,
        send_status=res.send_status,
        interrupt_payload=res.interrupt_payload
    )


# 1. 메일 처리 시작
@router.post(
    "/process",
    response_model=APIResponse[MailWorkflowResponse],
    status_code=status.HTTP_201_CREATED,
)
async def process_voice_mail(
    req: ProcessRequest, # body JSON → 자동 검증 (틀리면 422)
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
    user: CurrentUser = Depends(get_current_user), # 발신자는 서버가 채움
):
    res = await service.process(
        req.thread_id,
        req.audio_path,
        user.name,
        user.title,
        user.team,
    )
    return APIResponse.ok(data=_to_response(res))


# 2. 진행 기록 조회
@router.get("/{thread_id}/history", response_model=APIResponse[list[dict]])
async def get_history(
    thread_id: str, # 경로의 {thread_id}가 여기로 들어옴
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
):
    return APIResponse.ok(data=await service.get_history(thread_id))
