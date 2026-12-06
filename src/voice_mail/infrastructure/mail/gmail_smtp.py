"""Gmail SMTP 어댑터: 앱 비밀번호로 실제 메일 발송 (MAIL_BACKEND=gmail)

- smtplib은 파이썬 기본 라이브러리 → 새 패키지 설치 없음
- 단, smtplib은 "동기(기다리는 동안 멈춤)" 함수 → async 서버에서 그대로 부르면 서버 전체가 멈춤
->  asyncio.to_thread로 "다른 일꾼(스레드)"에게 맡기고, 우리는 await로 결과만 기다림
"""
import asyncio
import smtplib
from email.message import EmailMessage

from shared.core.logger import get_logger
from voice_mail.domain.service.mail_sender import MailSender

logger = get_logger(__file__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465                      # 465 = 처음부터 암호화(SSL)로 연결하는 포트


class GmailSmtpSender(MailSender):
    def __init__(self, address: str, app_password: str):
        self._address = address
        self._app_password = app_password # 비밀 값: 로그에 절대 찍지 않기

    def _send_sync(self, to: str, subject: str, body: str) -> None:
        """실제 발송 (동기). 실패하면 예외를 그대로 던짐 → send()에서 잡음"""
        msg = EmailMessage()                             
        msg["From"] = self._address
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)  # 본문 (한글도 알아서 인코딩)

        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as smtp: # with -> 끝나면 연결 자동 종료
            smtp.login(self._address, self._app_password)  
            smtp.send_message(msg)

    async def send(self, to: str, subject: str, body: str) -> bool:
        if not self._address or not self._app_password: # .env가 비어 있으면 시도도 안 함
            logger.warning("[gmail] GMAIL_ADDRESS / GMAIL_APP_PASSWORD가 없어 보내지 않았어요")
            return False

        try:
            await asyncio.to_thread(self._send_sync, to, subject, body)
            logger.info("[gmail] 발송 완료 → %s", to)
            return True
        except (smtplib.SMTPException, OSError) as e:
            logger.error("[gmail] 발송 실패 → %s: %s", to, type(e).__name__) # 메시지엔 비밀이 섞일 수 있어 타입만
            return False
