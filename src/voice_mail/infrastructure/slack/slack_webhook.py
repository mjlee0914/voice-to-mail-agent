"""Slack Incoming Webhook으로 검토 페이지 링크를 보내는 어댑터 (버튼 없이 링크만)"""
import httpx
from shared.core.logger import get_logger
from voice_mail.domain.service.notification_service import NotificationService

logger = get_logger(__file__)


class SlackWebhookNotifier(NotificationService):  # Port 상속 (engine 때와 같은 방식)
    def __init__(self, webhook_url: str, base_url: str):
        self._webhook_url = webhook_url  # 비밀 값: 로그에 절대 찍지 않기
        self._base_url = base_url.rstrip("/")  # 끝의 / 제거 → 링크에 //가 안 생기게

    async def send_review_request(self, thread_id, recipient_email, draft_subject, warning_count) -> bool:
        if not self._webhook_url: # .env에 URL이 없으면 보내지 않고 넘어감
            logger.warning("[slack] SLACK_WEBHOOK_URL이 없어 검토 링크를 보내지 않았어요 (thread=%s)", thread_id)
            return False

        link = f"{self._base_url}/v1/voice-mail/{thread_id}/review"      # 검토 페이지 경로
        lines = [
            "📧 *메일 초안 검토 요청*",
            f"받는 사람: {recipient_email or '—'}",
            f"제목: {draft_subject or '—'}",
        ]
        if warning_count:
            lines.append(f"⚠️ 확인 필요 {warning_count}건")
        lines.append(f"<{link}|검토 페이지 열기>")                     # Slack 링크 문법: <주소|보여줄 글자>

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(self._webhook_url, json={"text": "\n".join(lines)})   # HTTP 메서드
                resp.raise_for_status()                 # 4xx/5xx면 예외 → 아래 except로
            logger.info("[slack] 검토 링크 전송 완료 (thread=%s)", thread_id)
            return True
        except httpx.HTTPError as e:                    # 네트워크 · 타임아웃 · 4xx/5xx만 잡기 (bare except 금지)
            logger.error("[slack] 검토 링크 전송 실패 (thread=%s): %s", thread_id, type(e).__name__)
            return False
