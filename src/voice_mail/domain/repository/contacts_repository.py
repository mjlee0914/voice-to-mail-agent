"""
Protocol: 이 저장소는 이 규격을 가질 것이라는 약속, 약속만 하고 구현하지 않는다.
"""
from typing import Protocol, runtime_checkable

@runtime_checkable
class ContactsRepository(Protocol):
    async def find_email(self, name: str) -> str | None: ...
    async def register(self, name: str, email: str) -> None: ...
    async def list_all(self) -> dict[str, str]: ...
