"""
알림 Port: "검토 요청을 보낸다"는 약속만 (Slack인지 이메일인지는 domain이 모름)
- 구현(Adapter): infrastructure/slack/slack_webhook.py
- 실패해도 예외를 던지지 않고 False를 돌려준다 → 알림 실패가 메일 처리를 망치지 않게
"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class NotificationService(Protocol):
    async def send_review_request(
        self,
        thread_id: str,
        recipient_email: str | None,
        draft_subject: str | None,
        warning_count: int,
    ) -> bool: ...                         # 성공 여부 (True/False)
