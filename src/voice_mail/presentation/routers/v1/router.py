"""
[Voice Mail REST API]
- POST /v1/voice-mail/process              → 201, 음성 → 메일 초안 (검토 대기에서 멈추거나 실패로 끝남)
- GET  /v1/voice-mail/{thread_id}/history  → 200, 체크포인트 기록 (최신 → 과거)
"""
from uuid import uuid4
from fastapi import APIRouter, Depends, status, Request, File, Form, UploadFile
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

# 업로드 저장 폴더: 프로젝트 루트/data/uploads  (router.py에서 5단계 위 = 프로젝트 루트)
UPLOAD_DIR = Path(__file__).resolve().parents[5] / "data" / "uploads"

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

# 녹음 페이지 (HTML)
@router.get("/record", response_class=HTMLResponse)
async def record_page(
    request: Request,
    user: CurrentUser = Depends(get_current_user),                     # 발신자 정보를 주는 함수
):
    # None인 값(직함·팀 없음)은 빼고 이어 붙이기 → "마케팅팀 홍길동 대리"
    sender_label = " ".join(v for v in (user.team, user.name, user.title) if v)
    return templates.TemplateResponse(request, "record.html", {"sender_label": sender_label})


# 녹음 업로드 → 파일 저장 → /process와 같은 흐름
@router.post("/record", response_model=APIResponse[MailWorkflowResponse], status_code=status.HTTP_201_CREATED)
async def record_upload(
    thread_id: str = Form(min_length=2),                   # multipart의 글자 필드
    audio: UploadFile = File(...),                         # multipart의 파일 필드
    service: VoiceMailApplicationService = Depends(provide_voice_mail_service),
    user: CurrentUser = Depends(get_current_user),
):
    # 파일 이름은 사용자가 정한 값이라 경로에 그대로 쓰지 않음 (../ 같은 경로 공격 방지)
    #   → 확장자만 가져오고, 이름은 서버가 새로 만듦
    suffix = Path(audio.filename or "").suffix.lower() # "회의메모.WEBM" → ".webm"   (확장자만 꺼냄)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True) # data/uploads 폴더가 없으면 만듦 (있으면 그냥 넘어감)
    saved = UPLOAD_DIR / f"{uuid4().hex}{suffix}" # data/uploads/3f9a…c1.webm   (이름은 서버가 랜덤으로 새로 만듦)
    saved.write_bytes(await audio.read()) # 업로드된 오디오를 그 파일로 저장

    # 저장한 "파일 경로"를 그래프에 넘김 → /process와 똑같은 흐름
    res = await service.process(thread_id, str(saved), user.name, user.title, user.team)
    return APIResponse.ok(data=_to_response(res)) # 결과를 /process와 같은 모양으로 응답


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
