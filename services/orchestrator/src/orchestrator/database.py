"""Minimal persistence boundary; accepts standard hosted or local Postgres DSNs."""

import asyncio

import psycopg


class Database:
    def __init__(self, dsn: str, timeout: float = 2.0) -> None:
        self._dsn = dsn
        self._timeout = timeout

    async def ping(self) -> None:
        async with asyncio.timeout(self._timeout):
            async with await psycopg.AsyncConnection.connect(
                self._dsn, connect_timeout=max(2, int(self._timeout)), autocommit=True
            ) as connection:
                cursor = await connection.execute("SELECT 1")
                if await cursor.fetchone() != (1,):
                    raise RuntimeError("Unexpected database health response")
