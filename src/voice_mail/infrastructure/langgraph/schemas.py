"""LLM 출력 양식 (AudioExtraction, CritiqueResult)"""
# Gemini가 돌려줄 구조 (with_structured_output)

from pydantic import BaseModel, Field

class AudioExtraction(BaseModel):
    """process_audio가 Gemini에게 받는 구조"""

    transcript: str = Field(description="음성을 들은 그대로 받아 적은 원문")
    recipient_name: str | None = Field(description="수신자명, 말하지 않았으면 null")
    spoken_email: str | None = Field(description="수신자 이메일, 말하지 않았으면 null")
    draft_subject: str = Field(description="정중한 한국어 비즈니스 메일 제목 초안")
    draft_body: str = Field(description="정중한 한국어 비즈니스 메일 본문 초안")
    deadline: str | None = Field(description="업무기한, 말하지 않았으면 null")

class CritiqueResult(BaseModel):
    """critique_draft가 Gemini에게 받는 채점 결과"""

    score: int = Field(ge=1, le=5, description="채점 기준에 따른 1~5점 품질 점수")
    # refine_draft는 이 feedback을 읽고 고친다.
    feedback: str = Field(description="감점된 이유와, 어느 부분을 어떻게 고칠지 항목별로 구체적으로. 고칠 게 없으면 '수정 필요 없음")

class RefinedDraft(BaseModel):
    """refine_draft가 Gemini에게 받는 수정본"""

    draft_subject: str = Field(description="피드백을 반영한 메일 제목. 고칠 점이 없으면 원래 제목 그대로")
    draft_body: str = Field(description="피드백을 반영한 정중한 한국어 비즈니스 메일 본문 전체. 템플릿 형식과 줄바꿈 유지")
