from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class Database:
    def __init__(self, path: Path):
        self.engine = create_async_engine(
            URL.create("sqlite+aiosqlite", database=str(path))
        )
        event.listen(self.engine.sync_engine, "connect", self._configure_connection)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    @staticmethod
    def _configure_connection(connection, _record):
        connection.create_function(
            "casefold",
            1,
            lambda value: value.casefold() if value is not None else None,
            deterministic=True,
        )

    async def close(self):
        await self.engine.dispose()
