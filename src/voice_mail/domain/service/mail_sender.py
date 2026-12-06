"""
메일 발송 Port: "메일을 보낸다"는 약속만 (Gmail인지 콘솔인지는 domain이 모름)
- 구현(Adapter): infrastructure/mail/console_sender.py, infrastructure/mail/gmail_smtp.py
- 실패해도 예외를 던지지 않고 False를 돌려준다 → 발송 실패가 그래프를 터뜨리지 않게
  (notification_service.py와 같은 규칙)
"""
from typing import Protocol, runtime_checkable


@runtime_checkable
class MailSender(Protocol):
    async def send(
        self,
        to: str,
        subject: str,
        body: str,
    ) -> bool: ...                         # 성공 여부 (True/False)
