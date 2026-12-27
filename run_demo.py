"""Start the two services and the bus, run the agent scenario, then stop everything."""
import asyncio
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent
SERVERS = {9001: "demo.orders_service:app", 9002: "demo.inventory_service:app", 8280: "mini_synapse.server:app"}
REQUESTS = ["I want to buy 2 x LAPTOP", "I want to buy 9 x LAPTOP", "I want to buy 1 x MONITOR"]


def wait_until_ready(port: int, process: subprocess.Popen) -> None:
    for _ in range(100):
        if process.poll() is not None:
            raise SystemExit(f"The server on port {port} stopped. Is the port already in use?")
        try:
            httpx.get(f"http://127.0.0.1:{port}/openapi.json", trust_env=False, timeout=1)
            return
        except httpx.TransportError:
            time.sleep(0.2)
    raise SystemExit(f"The server on port {port} did not start.")


def main() -> None:
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    processes, files = [], []
    try:
        for port, app in SERVERS.items():
            file = open(logs / f"{app.split(':')[0]}.log", "w", encoding="utf-8")
            files.append(file)
            processes.append(subprocess.Popen(
                [sys.executable, "-m", "uvicorn", app, "--port", str(port)], cwd=ROOT, stdout=file, stderr=file))
        for port, process in zip(SERVERS, processes):
            wait_until_ready(port, process)
        from mcp_agents.scenario import run
        asyncio.run(run(sys.argv[1:] or REQUESTS))
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.wait()
        for file in files:
            file.close()


if __name__ == "__main__":
    main()
