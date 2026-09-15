"""Disposable databases and real local APIs for tests; never use active lab tables."""

import os
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

import httpx
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from scripts.manage_data import DEFAULT_DSN, ROOT, local_synthetic_target, migrate, seed


@dataclass
class SandboxDatabase:
    dsn: str = field(repr=False)
    name: str


@contextmanager
def disposable_database() -> Iterator[SandboxDatabase]:
    admin_dsn = os.getenv("TEST_DATABASE_ADMIN_URL") or DEFAULT_DSN
    if not local_synthetic_target(admin_dsn):
        raise RuntimeError("Integration tests require a local lab PostgreSQL admin connection.")
    name = "lab_test_" + uuid4().hex
    with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=3) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    dsn = make_conninfo(admin_dsn, dbname=name)
    try:
        yield SandboxDatabase(dsn=dsn, name=name)
    finally:
        # Name is generated here, never accepted from an environment variable or user argument.
        with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=3) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def available_port() -> int:
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        return int(connection.getsockname()[1])


@dataclass
class LiveStack:
    database: SandboxDatabase
    log_directory: Path
    ports: dict[str, int] = field(default_factory=dict)
    processes: list[subprocess.Popen[bytes]] = field(default_factory=list, repr=False)
    logs: list[BinaryIO] = field(default_factory=list, repr=False)

    @property
    def origin(self) -> str:
        return self.url("orchestrator")

    def url(self, service: str) -> str:
        return f"http://127.0.0.1:{self.ports[service]}"

    def start(self) -> None:
        modules = {
            "orchestrator": "orchestrator",
            **{
                f"{kind}-simulator": f"{kind}_simulator"
                for kind in ("payer", "ehr", "document", "communications")
            },
        }
        environment = os.environ.copy()
        environment.update(
            DATABASE_URL=self.database.dsn,
            AI_PROVIDER="mock",
            AI_MODEL="mock-v1",
            DATABRICKS_HOST="",
            DATABRICKS_TOKEN="",
            MLFLOW_TRACKING_URI="",
        )
        # Test the working source explicitly; distribution packaging is verified with Docker.
        sources = [ROOT, *ROOT.glob("packages/*/src"), *ROOT.glob("services/*/src")]
        environment["PYTHONPATH"] = os.pathsep.join(map(str, sources))
        for service in modules:
            if service not in self.ports:
                self.ports[service] = available_port()
        for kind in ("payer", "ehr", "document", "communications"):
            environment[f"{kind.upper()}_SERVICE_URL"] = self.url(f"{kind}-simulator")
        try:
            for service, module in modules.items():
                log = (self.log_directory / f"{service}.log").open("ab")
                self.logs.append(log)
                self.processes.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "uvicorn",
                            f"{module}.main:app",
                            "--host",
                            "127.0.0.1",
                            "--port",
                            str(self.ports[service]),
                        ],
                        cwd=ROOT,
                        env=environment,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                )
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if any(process.poll() is not None for process in self.processes):
                    raise RuntimeError(f"A test service stopped; inspect {self.log_directory}")
                try:
                    status = httpx.get(self.origin + "/system/status", timeout=3)
                    if status.status_code == 200 and status.json()["status"] == "healthy":
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            raise RuntimeError(f"Test service readiness timed out; inspect {self.log_directory}")
        except BaseException:
            self.stop()
            raise

    def stop(self) -> None:
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
        for process in self.processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        for log in self.logs:
            log.close()
        self.processes.clear()
        self.logs.clear()

    def restart(self) -> None:
        self.stop()
        self.start()


@contextmanager
def live_stack() -> Iterator[LiveStack]:
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    with disposable_database() as database:
        migrate(database.dsn)
        seed(database.dsn)
        with tempfile.TemporaryDirectory(prefix="lab-tests-", dir=cache) as directory:
            stack = LiveStack(database=database, log_directory=Path(directory))
            try:
                stack.start()
                yield stack
            finally:
                stack.stop()
