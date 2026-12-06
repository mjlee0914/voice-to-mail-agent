"""
[의존성] router가 Depends로 받을 것들

- provide_voice_mail_service: 자리표시자(placeholder) → 실제 service는 wiring이 dependency_overrides로 꽂음
- get_current_user: 현재 사용자(발신자) → v1은 .env, v3는 로그인 토큰으로 이 함수 몸통만 교체
"""
from dataclasses import dataclass
from shared.core.config import settings
from voice_mail.application.service import VoiceMailApplicationService


# 1. service 자리표시자 
#   여기서 직접 VoiceMailEngine을 만들면 presentation이 infrastructure에 의존 (DIP 위반)
#   → 빈 함수만 두고 일부러 에러를 던짐. wiring을 빠뜨리면 500으로 바로 드러남
def provide_voice_mail_service() -> VoiceMailApplicationService:
    raise NotImplementedError("VoiceMailApplicationService가 바인딩되지 않았습니다.")


# 2. 현재 사용자
@dataclass(frozen=True)
class CurrentUser:
    name: str
    title: str | None
    team: str | None


def get_current_user() -> CurrentUser:
    return CurrentUser(
        name=settings.SENDER_NAME,
        title=settings.SENDER_TITLE,
        team=settings.SENDER_TEAM,
    )
