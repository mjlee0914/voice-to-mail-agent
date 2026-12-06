"""
[Voice Mail REST API]
- POST /v1/voice-mail/process              → 201, 음성 → 메일 초안 (검토 대기에서 멈추거나 실패로 끝남)
- GET  /v1/voice-mail/{thread_id}/history  → 200, 체크포인트 기록 (최신 → 과거)
"""
from fastapi import APIRouter, Depends, status, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path
from shared.core.schemas import APIResponse
from voice_mail.domain.service.workflow_service import WorkflowExecutionResult
from voice_mail.application.service import VoiceMailApplicationService
from voice_mail.presentation.dependencies import CurrentUser, get_current_user, provide_voice_mail_service
from voice_mail.presentation.schemas import MailWorkflowResponse, ProcessRequest, EditsRequest, ApprovalRequest

router = APIRouter(prefix="/v1/voice-mail", tags=["Voice Mail API"])

# 템플릿 폴더: 이 파일 위치 기준으로 계산 → 서버를 어디서 실행하든 같은 폴더를 찾음
#   router.py → v1 → routers → presentation  (parents[2] = presentation 폴더)
TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"
templates = Jinja2Templates(directory=TEMPLATES_DIR)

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


# 3. 검토 페이지 (HTML) — Slack 링크가 여기로 옴
@router.get("/{thread_id}/review", response_class=HTMLResponse)
async def review_page(
    request: Request, # TemplateResponse에 꼭 필요
    thread_id: str,
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
):
    context = await service.get_review(thread_id)
    return templates.TemplateResponse(request, "review.html", context)


# 4. 수정 저장 (그래프는 멈춘 채로)
@router.post("/{thread_id}/edits", response_model=APIResponse[None])
async def save_edits(
    thread_id: str,
    req: EditsRequest,
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
):
    await service.save_edits(thread_id, req.recipient_email, req.draft_subject, req.draft_body)
    return APIResponse.ok(message="수정 내용을 저장했어요.")


# 5. 승인 또는 반려 → 그래프 재개
@router.post("/{thread_id}/approval", response_model=APIResponse[MailWorkflowResponse])
async def submit_approval(
    thread_id: str,
    req: ApprovalRequest,
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
):
    # human_review_node가 읽는 키 이름과 똑같이 맞춰서 넘김
    decision = req.model_dump() # {"action": ..., "recipient_email": ..., "draft_subject": ..., "draft_body": ...}
    res = await service.resume(thread_id, decision)
    return APIResponse.ok(data=_to_response(res))
