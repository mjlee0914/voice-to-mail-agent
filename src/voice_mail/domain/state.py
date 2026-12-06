import operator
from typing import Annotated, Literal, TypedDict

class VoiceMailState(TypedDict):
    """AsyncPostgresSaver에 저장되는 영속 상태 스키마"""
    # ── 입력 (API가 채움) 
    audio_path: str  # 음성 파일 경로 (bytes를 넣지 않음 → checkpoint가 가벼워짐)
    sender_name: str # 발신자 이름
    sender_title: str | None # 발신자 직함
    sender_team: str | None # 발신자 소속

    # ── 음성 추출 (process_audio)
    transcript: str  # 음성을 글로 옮긴 원문 (비어 있으면 무음/깨진 오디오 → fatal)
    recipient_name: str | None  # 받는 사람 이름 (음성에서 못 뽑으면 None)
    spoken_email: str | None  # 음성에서 직접 말한 이메일 (없으면 None)
    draft_subject: str  # 메일 제목 초안 (refine_draft, human_review가 덮어씀)
    draft_body: str  # 메일 본문 초안 (refine_draft, human_review가 덮어씀)
    deadline: str | None  # 음성에서 말한 마감 기한 (critic 채점 기준 중 하나)

    # ── 주소록 (sync_contacts)
    recipient_email: str | None  # 최종 받는 이메일 (주소록 > 음성 > 기본 규칙 순으로 결정)
    contact_status: Literal["matched", "registered", "guessed"]  # 기존 매칭 / 신규 등록 / 기본 규칙으로 추정
    contacts: dict[str, str]  # 갱신된 주소록 스냅샷 (이름 → 이메일), history API에서 보여줌

    # ── Self-Correction 루프 (critique_draft ⇄ refine_draft)
    quality_score: int  # critic 점수 1~5 (4 이상이면 통과)
    feedback: str  # critic이 남긴 최신 피드백 → refine_draft가 읽음
    iteration_count: int  # refine 횟수 (2 이상이면 점수와 상관없이 루프 종료)
    critique_history: Annotated[list[dict], operator.add]  # 시도별 {"score", "feedback"} 누적 → 검토 페이지 "자가수정 이력"

    # ── HITL (human_review)
    review_decision: Literal["approve", "reject"] | None  # 검토자의 결정 (대기 중이면 None)
    is_edited_by_human: bool  # 검토자가 제목/본문을 수정했는지

    # ── 콜백 노드 (모든 노드가 기록)
    fatal_error: str | None  # 진행 불가능한 문제 → 있으면 notify로 가서 END
    warnings: Annotated[list[str], operator.add]  # 진행은 하되 사용자에게 보여줄 경고 누적

    # ── 발송 (send_email)
    send_status: str | None  # 발송 결과 메시지 (발송 전이면 None)
