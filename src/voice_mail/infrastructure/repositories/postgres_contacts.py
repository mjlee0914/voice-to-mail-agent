# real Adapter (SQL)
from shared.infra.database import db_manager

class PostgresContactsRepository:
    """PostgreSQL contacts 테이블을 쓰는 주소록"""

    async def find_email(self, name: str) -> str | None:
        async with db_manager.pool.connection() as conn:
            # cur = cursor : 결과를 가르키는 손가락
            cur = await conn.execute("SELECT email FROM contacts WHERE name = %s", (name, )) # 튜플 값 1개짜리로 표현
            row = await cur.fetchone() # fetchone() : 결과에서 한 줄을 꺼낸다
        return row[0] if row else None

    async def register(self, name: str, email: str) -> None:
        async with db_manager.pool.connection() as conn:
            await conn.execute(
                # %s + tuple -> 값을 SQL 문자열에 직접 끼우지 않는다 (SQL injection 방지)
                "INSERT INTO contacts (name, email) VALUES (%s, %s) ON CONFLICT (name) DO NOTHING",
                (name, email),
            )

    async def list_all(self) -> dict[str, str]:
        async with db_manager.pool.connection() as conn:
            cur = await conn.execute("SELECT name, email FROM contacts")
            rows = await cur.fetchall() # fetchall(): 전부 꺼내기 

            # rows에서 n, e (name, email)을 하나씩 꺼내서 dict에 키:값으로 담는다.
        return {n: e for n, e in rows}
