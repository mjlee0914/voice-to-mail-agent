from langgraph.types import Command
from shared.core.exceptions import BadRequestException, NotFoundException
from shared.infra.database import DatabaseManager
from voice_mail.domain.repository.contacts_repository import ContactsRepository
from voice_mail.domain.enums import MailStatus
from voice_mail.domain.service.mail_sender import MailSender
from voice_mail.domain.service.workflow_service import VoiceMailWorkflowEngine, WorkflowExecutionResult
from voice_mail.infrastructure.langgraph.workflow import build_workflow_graph
from shared.core.logger import get_logger


logger = get_logger(__file__)

# helper
def _status_of(snapshot) -> MailStatus:
    """세이브 파일(snapshot)을 보고 지금 상태를 정한다 (get_review, resume에서 같이 씀)"""
    values = snapshot.values
    if "human_review" in snapshot.next:
        return MailStatus.WAITING_REVIEW
    if values.get("review_decision") == "approve":
        return MailStatus.SENT
    if values.get("review_decision") == "reject":
        return MailStatus.REJECTED
    return MailStatus.FAILED

# Port(VoiceMailWorkflowEngine)를 명시적으로 상속 → "이 클래스는 엔진 Port의 구현체"
class VoiceMailEngine(VoiceMailWorkflowEngine):
    def __init__(self, db_manager: DatabaseManager, contacts_repo: ContactsRepository, mail_sender: MailSender):
        self._db_manager = db_manager
        self._base_graph = build_workflow_graph(contacts_repo, mail_sender)

    async def run(
        self,
        thread_id: str,
        audio_path: str,
        sender_name: str,
        sender_title: str | None,
        sender_team: str | None,
    ) -> WorkflowExecutionResult:
        async with self._db_manager.pool.connection() as conn:
            # 1. pool에서 연결 빌리기 -> checkpointer -> compile
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)

            # 2. config
            config = {
                "configurable": {"thread_id": thread_id}
            }

            # 3. 처음 넣을 state
            initial = {
                "audio_path": audio_path,
                "sender_name": sender_name,
                "sender_title": sender_title,
                "sender_team": sender_team,
                "iteration_count": 0,
                "critique_history": [],
                "warnings": [],
                "is_edited_by_human": False,
                "fatal_error": None,
            }

            # 4. 실행 -> 저장된 상태 조회
            await app.ainvoke(initial, config)
            snapshot = await app.aget_state(config)
            values = snapshot.values
            # is_interrupted 가 True면 
            is_interrupted = bool(snapshot.next)

            # 5. 멈췄으면 interrupt payload 꺼내기
            payload = snapshot.tasks[0].interrupts[0].value if is_interrupted else None

            # 6. 상태 정하기: 멈춤 -> 검토 대기 / 아니면 실패
            status = MailStatus.WAITING_REVIEW if is_interrupted else MailStatus.FAILED

            return WorkflowExecutionResult(
                thread_id=thread_id,
                status=status,
                is_interrupted=is_interrupted,
                draft_subject=values.get("draft_subject"),
                draft_body=values.get("draft_body"),
                quality_score=values.get("quality_score"),
                fatal_error=values.get("fatal_error"),
                send_status=values.get("send_status"),
                warnings=values.get("warnings", []),
                interrupt_payload=payload,
            )

    async def get_history(self, thread_id: str) -> list[dict]:

        async with self._db_manager.pool.connection() as conn:
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)

            config = {"configurable": {"thread_id": thread_id}}
            history = [s async for s in app.aget_state_history(config)]

        return [
                {
                    "step": s.metadata.get("step"),
                    "next": s.next,
                    "quality_score": s.values.get("quality_score"),
                    "iteration_count": s.values.get("iteration_count"),
                }
                for s in history
            ]

    async def get_review(self, thread_id: str) -> dict:
        """[보기] 세이브 파일 읽기만 함 (실행 X) → 검토 페이지에 넘길 값"""
        async with self._db_manager.pool.connection() as conn:
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": thread_id}}
            snapshot = await app.aget_state(config)

        if not snapshot.values:  # 없는 thread_id면 values가 빈 dict
            raise NotFoundException("검토할 메일을 찾을 수 없어요.")

        return {
            "thread_id": thread_id,
            "is_waiting": "human_review" in snapshot.next,
            "status": _status_of(snapshot).value, 
            **snapshot.values,
        }

    async def save_edits(self, thread_id: str, recipient_email: str, draft_subject: str, draft_body: str) -> None:
        """[고치기] 멈춘 상태 그대로 값만 바꿔 다시 저장 (재생 X)"""
        async with self._db_manager.pool.connection() as conn:
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": thread_id}}

            snapshot = await app.aget_state(config)
            if "human_review" not in snapshot.next: # 멈춰 있지 않으면 고칠 수 없음
                raise BadRequestException("현재 검토 대기 중인 메일이 아니에요.")   # 400 예외

            # as_node는 넣지 않기! 넣으면 "human_review가 끝났다"로 보고 멈춤이 풀림
            await app.aupdate_state(config, {
                "recipient_email": recipient_email,
                "draft_subject": draft_subject,
                "draft_body": draft_body,
                "is_edited_by_human": True,
            })

            after = await app.aget_state(config)
            logger.info("[save_edits] 저장 후 next=%s (human_review면 멈춤 유지 OK)", after.next)

    async def resume(self, thread_id: str, decision: dict) -> WorkflowExecutionResult:
        """[이어 하기] 사람 결정으로 멈춘 곳부터 재개 → 발송 또는 반려로 끝남"""
        async with self._db_manager.pool.connection() as conn:
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)
            config = {"configurable": {"thread_id": thread_id}}

            snapshot = await app.aget_state(config)
            if "human_review" not in snapshot.next:
                raise BadRequestException("현재 검토 대기 중인 메일이 아니에요.")

            await app.ainvoke(Command(resume=decision), config)
            after = await app.aget_state(config)
            values = after.values

            return WorkflowExecutionResult(
                thread_id=thread_id,
                status=_status_of(after),
                is_interrupted=bool(after.next),
                draft_subject=values.get("draft_subject"),
                draft_body=values.get("draft_body"),
                quality_score=values.get("quality_score"),
                warnings=values.get("warnings", []),
                fatal_error=values.get("fatal_error"),
                send_status=values.get("send_status"),
            )

