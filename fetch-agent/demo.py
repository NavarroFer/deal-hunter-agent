"""
Local browser demo for the feedback fix list.

    python3 demo.py             # live if .env has NEBIUS_API_KEY + NEBIUS_MODEL_ID
    python3 demo.py --offline   # never reads .env, never calls Nebius
"""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Mapping

import feedback

_HERE = Path(__file__).resolve().parent
_MAX_BODY = 100_000


def make_server(
    port: int,
    env: Mapping[str, str] | None,
    base_url: str = feedback.NEBIUS_BASE_URL,
) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data).encode("utf-8"), "application/json")

        def _local_host(self) -> bool:
            # Blocks other websites from reaching this server through DNS rebinding.
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            return host in ("127.0.0.1", "localhost")

        def do_GET(self) -> None:
            if not self._local_host():
                return self._json(403, {"error": "Local access only."})
            if self.path == "/":
                page = (_HERE / "demo.html").read_bytes()
                return self._send(200, page, "text/html; charset=utf-8")
            if self.path == "/config":
                config = feedback.live_config(env)
                return self._json(200, {"live": bool(config), "model": config[1] if config else None})
            self._json(404, {"error": "Not found."})

        def do_POST(self) -> None:
            if not self._local_host():
                return self._json(403, {"error": "Local access only."})
            if self.path != "/analyze":
                return self._json(404, {"error": "Not found."})
            # A JSON content type forces a CORS preflight, so other sites cannot spend your credit.
            if self.headers.get_content_type() != "application/json":
                return self._json(415, {"error": "Send application/json."})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= _MAX_BODY:
                    raise ValueError("The request is empty or too large.")
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(data, dict) or not isinstance(data.get("text"), str):
                    raise ValueError("Send {\"text\": \"...\"}.")
                result = feedback.analyze(data["text"], env=env, base_url=base_url)
            except (ValueError, RecursionError) as exc:
                return self._json(400, {"error": str(exc)})
            self._json(200, result)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Feedback fix list demo")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--offline", action="store_true", help="Simulated mode, no .env, no network.")
    args = parser.parse_args()

    env: Mapping[str, str] = {}
    if not args.offline:
        try:
            from dotenv import load_dotenv

            load_dotenv(_HERE / ".env")
        except ImportError:
            print("python-dotenv is not installed: .env was not read. Use .venv/bin/python demo.py")
        env = os.environ

    server = make_server(args.port, env)
    mode = "LIVE (each run calls Nebius and uses credit)" if feedback.live_config(env) else "SIMULATED"
    print(f"Feedback fix list: http://127.0.0.1:{server.server_address[1]}  [{mode}]")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
