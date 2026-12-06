"""도메인 상태값 (문자열 오타 방지용 enum)"""
from enum import StrEnum


class MailStatus(StrEnum):
    """그래프 실행 결과 상태 (engine이 snapshot을 보고 정함)"""
    WAITING_REVIEW = "WAITING_REVIEW"  # human_review의 interrupt에서 멈춤 → 사람 검토 대기
    FAILED = "FAILED"                  # fatal_error → notify → END (초안 없음)
    SENT = "SENT"                      # 승인 → send_email까지 감 (resume 후)
    REJECTED = "REJECTED"              # 반려 → 발송 없이 END (resume 후)
