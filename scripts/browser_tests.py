"""Build and test the real frontend against a disposable synthetic API/database stack."""

import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

from scripts.manage_data import ROOT
from scripts.test_stack import available_port, live_stack


@contextmanager
def evaluation_stack() -> Iterator[str]:
    """Recorded-only evaluation API with a disposable SQLite store and no provider access."""
    with tempfile.TemporaryDirectory(prefix="lab-evaluation-browser-") as directory:
        port = available_port()
        origin = f"http://127.0.0.1:{port}"
        environment = os.environ.copy()
        environment.update(
            LAB_TEST_EVALUATION_DATABASE=str(Path(directory) / "evaluation.sqlite3"),
            LAB_TEST_EVALUATION_PORT=str(port),
            EVALUATION_ENABLE_LIVE="0",
            EVALUATION_PRICE_PROFILE="",
            AI_PROVIDER="mock",
            AI_MODEL="mock-v1",
        )
        code = (
            "import os; from pathlib import Path; import uvicorn; "
            "from evaluation.api import create_app; from evaluation.case_prep import ROOT; "
            "port=int(os.environ['LAB_TEST_EVALUATION_PORT']); "
            "app=create_app(database_path=Path(os.environ['LAB_TEST_EVALUATION_DATABASE']), "
            "recorded_roots=(ROOT/'evaluation/recorded',), live_enabled=False, "
            "price_profile='', port=port); "
            "uvicorn.run(app,host='127.0.0.1',port=port,log_level='warning')"
        )
        (ROOT / ".cache").mkdir(exist_ok=True)
        with (ROOT / ".cache/evaluation-browser-server.log").open("wb") as log:
            server = subprocess.Popen(
                [sys.executable, "-c", code],
                cwd=ROOT,
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        raise RuntimeError(
                            "Evaluation test server stopped. "
                            "Inspect .cache/evaluation-browser-server.log"
                        )
                    try:
                        if httpx.get(origin + "/health", timeout=2).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Evaluation test server readiness timed out.")
                yield origin
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def main() -> int:
    environment = os.environ.copy()
    environment["NEXT_BUILD_DIR"] = ".next-verification"
    subprocess.run(["npm", "run", "build"], cwd=ROOT, env=environment, check=True)
    with live_stack() as stack, evaluation_stack() as evaluation_origin:
        port = available_port()
        environment.update(
            ORCHESTRATOR_URL=stack.origin,
            LAB_TEST_UI_URL=f"http://127.0.0.1:{port}",
            LAB_TEST_DATABASE_NAME=stack.database.name,
            EVALUATION_SERVICE_URL=evaluation_origin,
            LAB_TEST_EVALUATION_ISOLATED="1",
        )
        with (ROOT / ".cache/browser-server.log").open("wb") as log:
            server = subprocess.Popen(
                [
                    "node",
                    str(ROOT / "node_modules/next/dist/bin/next"),
                    "start",
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=ROOT / "apps/web",
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        raise RuntimeError(
                            "Frontend test server stopped. Inspect .cache/browser-server.log"
                        )
                    try:
                        response = httpx.get(environment["LAB_TEST_UI_URL"] + "/cases", timeout=3)
                        if response.status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError("Frontend test server readiness timed out.")
                result = subprocess.run(
                    ["npx", "playwright", "test"], cwd=ROOT, env=environment, check=False
                )
                return result.returncode
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


if __name__ == "__main__":
    raise SystemExit(main())
