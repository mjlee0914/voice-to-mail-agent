# 가짜 Adapter (dict) -> DB없이 테스트
# duck typing

class InMemoryContactsRepository:
    """dict로 흉내 내는 주소록 (테스트용)"""
    # Port가 async로 약속 -> 기다릴 일이 없지만 async를 붙인다

    # 생성자: 처음 주소록 받기
    def __init__(self, initial: dict[str, str] | None = None):
        self._data = dict(initial or {})

    # find_email : 이름으로 찾기
    async def find_email(self, name: str) -> str | None:
        return self._data.get(name)

    # register: 새로 등록
    async def register(self, name: str, email: str) -> None:
        # setdefault: 이미 있으면 그대로 두고 없을때만 넣음
        # Postgres의 ON CONFLICT DO NOTHING과 똑같이 동작하게 맞춘다
        self._data.setdefault(name, email)

    # list_all: 전체 목록
    async def list_all(self) -> dict[str, str]:
        return dict(self._data)

