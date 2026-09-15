"""Optional host-native API runner; PostgreSQL must already be running."""

import argparse
import os
import signal
import socket
import subprocess
import sys
import time


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-port", type=int, default=8000)
    args = parser.parse_args()
    kinds = ["orchestrator", "payer", "ehr", "document", "communications"]
    ports = [args.base_port + index for index in range(len(kinds))]
    if not 1024 <= ports[0] <= ports[-1] <= 65535:
        parser.error("Use a base port between 1024 and 65531.")
    # Refuse port collisions before launching any process.
    for port in ports:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    environment = os.environ.copy()
    for kind, port in zip(kinds[1:], ports[1:], strict=True):
        environment.setdefault(f"{kind.upper()}_SERVICE_URL", f"http://127.0.0.1:{port}")
    processes: list[subprocess.Popen[bytes]] = []

    def stop(signum: int, frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        for kind, port in zip(kinds, ports, strict=True):
            module = "orchestrator" if kind == "orchestrator" else f"{kind}_simulator"
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        f"{module}.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                    ],
                    env=environment,
                )
            )
        print(f"Lab APIs starting at http://127.0.0.1:{ports[0]}. Ctrl+C stops them.", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
