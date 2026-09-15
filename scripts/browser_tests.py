"""Build and test the real frontend against a disposable synthetic API/database stack."""

import os
import subprocess
import time

import httpx

from scripts.manage_data import ROOT
from scripts.test_stack import available_port, live_stack


def main() -> int:
    environment = os.environ.copy()
    environment["NEXT_BUILD_DIR"] = ".next-verification"
    subprocess.run(["npm", "run", "build"], cwd=ROOT, env=environment, check=True)
    with live_stack() as stack:
        port = available_port()
        environment.update(
            ORCHESTRATOR_URL=stack.origin,
            LAB_TEST_UI_URL=f"http://127.0.0.1:{port}",
            LAB_TEST_DATABASE_NAME=stack.database.name,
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
