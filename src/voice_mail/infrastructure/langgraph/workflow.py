# 조건부 분기와 루프 제어 (Step 3)
from langgraph.graph import END, START, StateGraph
from voice_mail.domain.state import VoiceMailState
from voice_mail.infrastructure.langgraph.nodes import critique_draft_node, make_sync_contacts_node, process_audio_node, refine_draft_node, send_email_node
from voice_mail.domain.repository.contacts_repository import ContactsRepository


def route_after_critique(state: VoiceMailState) -> str:
    """점수 통과 or 횟수 초과 -> 발송 쪽으로, 아니면 -> 다시 고치기"""
    if state["quality_score"] >= 4 or state.get("iteration_count", 0) >= 2:
        return "send_email"
    return "refine_draft"

def build_workflow_graph(contacts_repo: ContactsRepository) -> StateGraph:
    workflow = StateGraph(VoiceMailState)

    # 노드 등록: ("그래프 안 이름", 함수)
    workflow.add_node("process_audio", process_audio_node)
    workflow.add_node("sync_contacts", make_sync_contacts_node(contacts_repo))     # ← closure 공장 호출!
    workflow.add_node("critique_draft", critique_draft_node)
    workflow.add_node("refine_draft", refine_draft_node)
    workflow.add_node("send_email", send_email_node)

    # 일직선 구간
    workflow.add_edge(START, "process_audio")
    workflow.add_edge("process_audio", "sync_contacts")
    workflow.add_edge("sync_contacts", "critique_draft")

    # 갈림길 (신호등)
    workflow.add_conditional_edges(
        "critique_draft",
        route_after_critique,
        {"refine_draft": "refine_draft", "send_email": "send_email"},
    )

    # 루프: 고친 뒤에는 다시 채점
    workflow.add_edge("refine_draft", "critique_draft")
    workflow.add_edge("send_email", END)

    return workflow



if __name__ == "__main__":
    import asyncio
    from langgraph.checkpoint.memory import InMemorySaver
    from voice_mail.infrastructure.repositories.memory_contacts import InMemoryContactsRepository

    async def main():
        repo = InMemoryContactsRepository({"이서현": "seohyun.lee@example.com"})
        graph = build_workflow_graph(repo).compile(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": "test-1"}}
        initial = {
            "audio_path": "../data/samples/ko_female_messy.wav",
            "sender_name": "마케팅팀 김민준",
            "iteration_count": 0,
            "critique_history": [],
            "warnings": [],
            "is_edited_by_human": False,
        }
        result = await graph.ainvoke(initial, config)
        print("최종 점수:", result["quality_score"], "| refine 횟수:", result["iteration_count"])
        for i, c in enumerate(result["critique_history"], 1):
            print(f"[{i}차] {c['score']}점 - {c['feedback'][:80]}")
        print("\n최종 본문:\n" + result["draft_body"])

    asyncio.run(main())
