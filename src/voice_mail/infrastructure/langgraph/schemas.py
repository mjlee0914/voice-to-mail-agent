"""LLM 출력 양식 (AudioExtraction)"""
from pydantic import BaseModel, Field

class AudioExtraction(BaseModel):
    """process_audio가 Gemini에게 받는 구조"""

    transcript: str = Field(description="음성을 들은 그대로 받아 적은 원문")
    recipient_name: str | None = Field(description="수신자명, 말하지 않았으면 null")
    spoken_email: str | None = Field(description="수신자 이메일, 말하지 않았으면 null")
    draft_subject: str = Field(description="정중한 한국어 비즈니스 메일 제목 초안")
    draft_body: str = Field(description="정중한 한국어 비즈니스 메일 본문 초안")
    deadline: str | None = Field(description="업무기한, 말하지 않았으면 null")
