"""
[voice_mail DI 조립] Port ↔ 실제 구현체(Adapter) 연결
- 유일하게 infrastructure를 import하는 곳 (다른 계층은 Port만 앎 → DIP)
"""
from fastapi import FastAPI
from shared.infra.database import db_manager
from voice_mail.application.service import VoiceMailApplicationService
from voice_mail.infrastructure.langgraph.engine import VoiceMailEngine
from voice_mail.infrastructure.repositories.postgres_contacts import PostgresContactsRepository
from voice_mail.presentation.dependencies import provide_voice_mail_service

# 부품은 모듈 레벨에서 한 번만 생성 → 모든 요청이 같은 객체 공유
contacts_repo = PostgresContactsRepository()
workflow_engine = VoiceMailEngine(db_manager=db_manager, contacts_repo=contacts_repo)


def create_voice_mail_service() -> VoiceMailApplicationService:
    return VoiceMailApplicationService(workflow_engine=workflow_engine)


def wire_voice_mail_dependencies(app: FastAPI) -> None:
    app.dependency_overrides.update({
        provide_voice_mail_service: create_voice_mail_service,     # placeholder 함수 → 진짜 생성 함수
    })
