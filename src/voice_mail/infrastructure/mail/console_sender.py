"""콘솔 출력 어댑터: 실제로 보내지 않고 로그에만 찍음 (테스트·개발용, MAIL_BACKEND=console)"""
from shared.core.logger import get_logger
from voice_mail.domain.service.mail_sender import MailSender

logger = get_logger(__file__)


class ConsoleMailSender(MailSender):  # Port 상속 (Slack 어댑터와 같은 방식)
    async def send(self, to: str, subject: str, body: str) -> bool:
        logger.info("[console_mail] To: %s", to)
        logger.info("[console_mail] Subject: %s", subject)
        logger.info("[console_mail] Body:\n%s", body)
        return True # 콘솔 출력은 실패할 일이 없으니 성공
