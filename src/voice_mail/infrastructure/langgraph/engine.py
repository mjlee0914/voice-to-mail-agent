from shared.infra.database import DatabaseManager
from voice_mail.domain.repository.contacts_repository import ContactsRepository
from voice_mail.domain.enums import MailStatus
from voice_mail.domain.service.workflow_service import VoiceMailWorkflowEngine, WorkflowExecutionResult
from voice_mail.infrastructure.langgraph.workflow import build_workflow_graph
from shared.core.logger import get_logger

logger = get_logger(__file__)

# Port(VoiceMailWorkflowEngine)를 명시적으로 상속 → "이 클래스는 엔진 Port의 구현체"
class VoiceMailEngine(VoiceMailWorkflowEngine):
    def __init__(self, db_manager: DatabaseManager, contacts_repo: ContactsRepository):
        self._db_manager = db_manager
        self._base_graph = build_workflow_graph(contacts_repo)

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
