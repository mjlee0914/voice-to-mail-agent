# router와 engine 사이에서 "무엇을 어떤 순서로 할지" 정함

from shared.core.logger import get_logger
from voice_mail.domain.service.notification_service import NotificationService
from voice_mail.domain.service.workflow_service import VoiceMailWorkflowEngine, WorkflowExecutionResult
from voice_mail.domain.enums import MailStatus

logger = get_logger(__file__)

class VoiceMailApplicationService:

    def __init__(
            self,
            workflow_engine: VoiceMailWorkflowEngine,
            notification_service: NotificationService,
            ):
        self._workflow_engine = workflow_engine
        self._notification_service = notification_service

    async def process(
            self,
            thread_id: str,
            audio_path: str,
            sender_name: str,
            sender_title: str  | None,
            sender_team: str  | None,
    ) -> WorkflowExecutionResult:
        
        result = await self._workflow_engine.run(
            thread_id=thread_id,
            audio_path=audio_path,
            sender_name=sender_name,
            sender_title=sender_title,
            sender_team=sender_team
        )
        if result.status == MailStatus.WAITING_REVIEW:
            payload = result.interrupt_payload or {}
            sent = await self._notification_service.send_review_request(
                thread_id=thread_id,
                recipient_email=payload.get("recipient_email"),
                draft_subject=result.draft_subject,
                warning_count=len(result.warnings),
            )
            # 알림이 실패해도 메일 처리 결과는 그대로 돌려줌 (사용자는 링크를 직접 열 수 있음)
            if not sent:
                logger.warning("[service] 검토 링크 알림 실패 (thread=%s)", thread_id)
            
        return result

    async def get_history(self, thread_id: str) -> list[dict]:
        return await self._workflow_engine.get_history(thread_id)

    async def get_review(self, thread_id: str) -> dict:
        return await self._workflow_engine.get_review(thread_id)

    async def save_edits(self, thread_id: str, recipient_email: str, draft_subject: str, draft_body: str) -> None:
        await self._workflow_engine.save_edits(thread_id, recipient_email, draft_subject, draft_body)

    async def resume(self, thread_id: str, decision: dict) -> WorkflowExecutionResult:
        return await self._workflow_engine.resume(thread_id, decision)
