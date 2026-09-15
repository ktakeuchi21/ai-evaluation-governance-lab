import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg.rows import dict_row

DEFAULT_DSN = "postgresql://lab:lab_local_only@127.0.0.1:5432/lab"


class Database:
    def __init__(self, dsn: str | None = None, timeout: float = 5.0) -> None:
        self._dsn = dsn or os.getenv("DATABASE_URL") or DEFAULT_DSN
        self._timeout = timeout

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[psycopg.AsyncConnection[dict[str, Any]]]:
        async with asyncio.timeout(self._timeout):
            async with await psycopg.AsyncConnection.connect(
                self._dsn, connect_timeout=2, row_factory=dict_row
            ) as connection:
                await connection.execute(
                    "SELECT set_config('statement_timeout', %s, true)",
                    (str(int(self._timeout * 1000)),),
                )
                yield connection

    async def ping(self) -> None:
        async with self.connection() as connection:
            await connection.execute("SELECT 1")


def register_database_errors(app: FastAPI) -> None:
    async def unavailable(request: Request, error: Exception) -> JSONResponse:
        # No exception text, DSNs, statements, or submitted payloads leave the service.
        return JSONResponse(
            status_code=503,
            content={"detail": "Database unavailable or not initialized. Apply lab migrations."},
        )

    app.add_exception_handler(psycopg.Error, unavailable)
    app.add_exception_handler(TimeoutError, unavailable)
