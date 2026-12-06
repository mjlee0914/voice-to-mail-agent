import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # LLM 모델 설정
    API_KEY: str = os.getenv("GOOGLE_API_KEY", "")
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "google_genai")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-3.5-flash")

    # PostgreSQL 접속 정보
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/voice_to_mail_agent",
    )

    # Langfuse 설정
    LANGFUSE_PUBLIC_KEY: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    LANGFUSE_SECRET_KEY: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    LANGFUSE_HOST: str = os.getenv("LANGFUSE_HOST", "http://localhost:3000")

    # Slack Webhook 설정
    SLACK_WEBHOOK_URL: str = os.getenv("SLACK_WEBHOOK_URL", "")

    # Slack 검토 링크 앞부분 (끝에 / 없이)
    APP_BASE_URL: str = os.getenv("APP_BASE_URL", "http://localhost:8000")

    SENDER_NAME: str = os.getenv("SENDER_NAME", "")
    SENDER_TEAM: str | None = os.getenv("SENDER_TEAM", "") or None
    SENDER_TITLE: str | None = os.getenv("SENDER_TITLE", "") or None

    # 메일 발송: console(출력만, 기본값) | gmail(실제 발송)
    MAIL_BACKEND: str = os.getenv("MAIL_BACKEND", "console")
    GMAIL_ADDRESS: str = os.getenv("GMAIL_ADDRESS", "")
    GMAIL_APP_PASSWORD: str = os.getenv("GMAIL_APP_PASSWORD", "")   # 비밀 값: 로그에 절대 찍지 않기

settings = Settings()
