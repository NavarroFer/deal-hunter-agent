"""
Local web front end for Deal Hunter Agent. Same logic as the chat agent.

    .venv/bin/python web.py      # http://127.0.0.1:8788

Reads .env. "Enviar orden" sends a real email when RESEND_API_KEY is set.
"""

from __future__ import annotations

import argparse
import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import deal_hunter

_HERE = Path(__file__).resolve().parent
_MAX_BODY = 4_000_000
_SENDER = "web-local"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        for name, value in self._extra_headers():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _extra_headers(self) -> list[tuple[str, str]]:
        return []

    def _sender(self) -> str:
        return _SENDER

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _allowed_host(self) -> bool:
        # Blocks other websites from reaching this server through DNS rebinding.
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def do_GET(self) -> None:
        if not self._allowed_host():
            return self._json(403, {"error": "Solo acceso local."})
        if self.path != "/":
            return self._json(404, {"error": "No existe."})
        self._send(200, (_HERE / "web.html").read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if not self._allowed_host():
            return self._json(403, {"error": "Solo acceso local."})
        # A JSON content type forces a CORS preflight, so other sites cannot send orders.
        if self.path != "/message" or self.headers.get_content_type() != "application/json":
            return self._json(404, {"error": "No existe."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= _MAX_BODY:
                raise ValueError("El pedido está vacío o es demasiado grande (máximo 4 MB).")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            text = body["text"]
            if not isinstance(text, str):
                raise ValueError("Falta el texto.")
            files = [(str(f["name"]), str(f["mime"]), base64.b64decode(f["data"]))
                     for f in body.get("files", [])[:5]]
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return self._json(400, {"error": "No pude leer el pedido (máximo 4 MB)."})
        try:
            result = deal_hunter.run(
                text, sender=self._sender(), load_attachments=(lambda: files) if files else None
            )
        except Exception as exc:
            return self._json(500, {"error": f"No pude completar el pedido ({type(exc).__name__})."})
        # failure is only for the agent log. The web client treats an "error" key as a hard failure.
        result.pop("failure", None)
        self._json(200, result)


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Deal Hunter Agent web front end")
    parser.add_argument("--port", type=int, default=8788)
    args = parser.parse_args()
    try:
        from dotenv import load_dotenv

        load_dotenv(_HERE / ".env")
    except ImportError:
        print("python-dotenv is not installed: .env was not read. Use .venv/bin/python web.py")
    server = make_server(args.port)
    print(f"Deal Hunter: http://127.0.0.1:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
