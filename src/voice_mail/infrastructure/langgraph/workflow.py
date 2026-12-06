# 조건부 분기와 루프 제어 (Step 3)
from langgraph.graph import END, START, StateGraph
from voice_mail.domain.state import VoiceMailState
from voice_mail.infrastructure.langgraph.nodes import critique_draft_node, make_sync_contacts_node, notify_node, process_audio_node, refine_draft_node, make_send_email_node, human_review_node
from voice_mail.domain.repository.contacts_repository import ContactsRepository
from voice_mail.domain.service.mail_sender import MailSender


def route_after_critique(state: VoiceMailState) -> str:
    """점수 통과 or 횟수 초과 -> HITL 쪽으로, 아니면 -> 다시 고치기"""
    if state["quality_score"] >= 4 or state.get("iteration_count", 0) >= 2:
        return "human_review"
    return "refine_draft"

def route_after_review(state: VoiceMailState) -> str:
    """승인 → 발송, 반려 → 종료"""
    if state["review_decision"] == "approve":
        return "send_email"
    return END

def route_on_fatal(next_node: str):
    """fatal_error가 있으면 notify, 없으면 next_node로 가는 router를 만들어 돌려준다"""
    def router(state: VoiceMailState) -> str:
        return "notify" if state.get("fatal_error") else next_node
    return router

def build_workflow_graph(contacts_repo: ContactsRepository, mail_sender: MailSender) -> StateGraph:
    workflow = StateGraph(VoiceMailState)

    # 노드 등록: ("그래프 안 이름", 함수)
    workflow.add_node("process_audio", process_audio_node)
    workflow.add_node("sync_contacts", make_sync_contacts_node(contacts_repo))     # ← closure 공장 호출!
    workflow.add_node("critique_draft", critique_draft_node)
    workflow.add_node("refine_draft", refine_draft_node)
    workflow.add_node("send_email", make_send_email_node(mail_sender))
    workflow.add_node("human_review", human_review_node)
    workflow.add_node("notify", notify_node)

    # 일직선 구간
    workflow.add_edge(START, "process_audio")
    workflow.add_conditional_edges(
    "process_audio",
    route_on_fatal("sync_contacts"),
    {"sync_contacts": "sync_contacts", "notify": "notify"},
)
    workflow.add_edge("sync_contacts", "critique_draft")

    # 갈림길 (신호등)
    workflow.add_conditional_edges(
        "critique_draft",
        route_after_critique,
        {"human_review": "human_review", "refine_draft": "refine_draft"},
    )

    workflow.add_conditional_edges(
        "human_review",
        route_after_review,
        {"send_email": "send_email", END: END}
    )
    # 루프: 고친 뒤에는 다시 채점
    workflow.add_edge("refine_draft", "critique_draft")
    workflow.add_edge("send_email", END)
    workflow.add_edge("notify", END)

    return workflow


if __name__ == "__main__":
    # 테스트 도구 (HITL 2단계: 멈춤 확인 → 사람 결정으로 재개)
    #   승인: uv run python -m voice_mail.infrastructure.langgraph.workflow
    #   반려: uv run python -m voice_mail.infrastructure.langgraph.workflow reject
    import asyncio
    import sys
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    from voice_mail.infrastructure.repositories.memory_contacts import InMemoryContactsRepository
    from voice_mail.infrastructure.mail.console_sender import ConsoleMailSender

    action = sys.argv[1] if len(sys.argv) > 1 else "approve"

    async def main():
        repo = InMemoryContactsRepository({"이서현": "seohyun.lee@example.com"})
        graph = build_workflow_graph(repo, ConsoleMailSender()).compile(
            checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": f"test-{action}"}}
        initial = {
            "audio_path": "../data/samples/ko_female_messy.wav",
            "sender_team": "마케팅팀",
            "sender_name": "김민준",
            "sender_title": "대리",
            "iteration_count": 0,
            "critique_history": [],
            "warnings": [],
            "is_edited_by_human": False,
        }
        # ── 1단계: 실행 → human_review의 interrupt에서 멈춤 (API 사용)
        result = await graph.ainvoke(initial, config)
        print("점수:", result["quality_score"], "| refine 횟수:", result["iteration_count"])
        for i, c in enumerate(result["critique_history"], 1):
            print(f"  [{i}차] {c['score']}점 - {c['feedback'][:80]}")

        snapshot = await graph.aget_state(config)
        print("\n멈춘 곳:", snapshot.next)  # ('human_review',) 이면 멈춤 성공
        payload = snapshot.tasks[0].interrupts[0].value  # interrupt({...})에 넘긴 dict
        print("검토 요청 → 받는 사람:", payload["recipient_email"], f"({payload['contact_status']})")
        print("검토 요청 → 제목:", payload["draft_subject"])

        # ── 2단계: 사람의 결정으로 재개 (send_email만 돌아서 API 사용 없음)
        if action == "approve":
            decision = {
                "action": "approve",
                "draft_subject": "[검토 완료] " + payload["draft_subject"],  # 사람이 제목을 고쳤다고 가정
                "draft_body": payload["draft_body"],
            }
        else:
            decision = {"action": "reject"}
        result = await graph.ainvoke(Command(resume=decision), config)

        print("\n결정:", result["review_decision"], "| 사람 수정:", result["is_edited_by_human"])
        print("발송 상태:", result.get("send_status"))  # 반려면 None (send_email을 안 탐)
        print("남은 노드:", (await graph.aget_state(config)).next)  # () 이면 끝까지 감

    asyncio.run(main())
