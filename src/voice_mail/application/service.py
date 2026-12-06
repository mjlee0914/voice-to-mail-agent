# router와 engine 사이에서 "무엇을 어떤 순서로 할지" 정함

from voice_mail.domain.service.workflow_service import VoiceMailWorkflowEngine, WorkflowExecutionResult
from voice_mail.domain.enums import MailStatus


class VoiceMailApplicationService:

    def __init__(self, workflow_engine: VoiceMailWorkflowEngine):
        self._workflow_engine = workflow_engine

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
            ...
            # TODO(Slack): 검토 페이지 링크 알림 — NotificationPort 생기면 여기서 호출
        return result

    async def get_history(self, thread_id: str) -> list[dict]:
        return await self._workflow_engine.get_history(thread_id)

    async def get_review(self, thread_id: str) -> dict:
        return await self._workflow_engine.get_review(thread_id)

    async def save_edits(self, thread_id: str, recipient_email: str, draft_subject: str, draft_body: str) -> None:
        await self._workflow_engine.save_edits(thread_id, recipient_email, draft_subject, draft_body)

    async def resume(self, thread_id: str, decision: dict) -> WorkflowExecutionResult:
        return await self._workflow_engine.resume(thread_id, decision)
