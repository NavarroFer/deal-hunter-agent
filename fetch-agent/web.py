"""
Local web front end for Deal Hunter Agent. Same logic as the chat agent.

    .venv/bin/python web.py      # http://127.0.0.1:8788

Reads .env. "Enviar orden" sends a real email when RESEND_API_KEY is set.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import deal_hunter
import quotes

_HERE = Path(__file__).resolve().parent
_DEMO_RESULT = _HERE / "examples" / "comparacion-demo.json"
_MAX_BODY = 4_000_000
_MAX_API_BODY = 32 * 1024 * 1024
_SENDER = "web-local"
_COOKIE = "dh_session"
_TOKEN = re.compile(r"[A-Za-z0-9_-]{22}")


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

    def _session_token(self) -> str | None:
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(_COOKIE)
        except CookieError:
            return None
        return morsel.value if morsel and _TOKEN.fullmatch(morsel.value) else None

    def _sender(self) -> str:
        token = self._session_token()
        return f"web-{token}" if token else _SENDER

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def _allowed_host(self) -> bool:
        # Blocks other websites from reaching this server through DNS rebinding.
        return self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

    def do_GET(self) -> None:
        if not self._allowed_host():
            return self._json(403, {"error": "Solo acceso local."})
        path = urlsplit(self.path)
        if path.path == "/demo-comparison":
            try:
                preference = parse_qs(path.query).get("preference", ["null"])[0]
                weights = quotes.priority_weights(json.loads(preference))
            except (ValueError, RecursionError):
                return self._json(400, {"error": "Elegí una prioridad válida."})
            try:
                sample = json.loads(_DEMO_RESULT.read_text(encoding="utf-8"))
            except OSError:
                return self._json(500, {"error": "Falta el resultado de la demo."})
            return self._json(200, deal_hunter.rank_demo(sample, weights))
        if self.path != "/":
            return self._json(404, {"error": "No existe."})
        self._send(200, (_HERE / "web.html").read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if not self._allowed_host():
            return self._json(403, {"error": "Solo acceso local."})
        # A JSON content type forces a CORS preflight, so other sites cannot send orders.
        api_request = self.path == "/api-comparison"
        if (not api_request and self.path != "/message") or self.headers.get_content_type() != "application/json":
            return self._json(404, {"error": "No existe."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            limit = _MAX_API_BODY if api_request else _MAX_BODY
            if not 0 < length <= limit:
                return self._json(413, {"error": "El pedido está vacío o supera el tamaño admitido."})
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            revision = body.get("comparison_revision")
            if revision is not None and (not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{32}", revision)):
                raise ValueError("La comparación no es válida.")
            preference = body.get("preference")
            options = ({"weights": quotes.priority_weights(preference) if preference is not None else None,
                        "keep_comparison": True} if "preference" in body else {})
            if api_request and body.get("action") == "rerank":
                comparison_id = body.get("comparison_id")
                if not isinstance(comparison_id, str) or not re.fullmatch(r"[0-9a-f]{32}", comparison_id):
                    raise ValueError("Falta la comparación.")
                return self._json(200, deal_hunter.rerank(
                    self._sender(), comparison_id, quotes.priority_weights(preference),
                ))
            text = body["text"]
            if not isinstance(text, str):
                raise ValueError("Falta el texto.")
            comparison_currency = body.get("comparison_currency") if api_request else None
            if comparison_currency not in (None, "ARS", "USD"):
                return self._json(400, {"error": "Elegí ARS o USD como moneda de comparación."})
            uploaded = body.get("files", [])
            if not isinstance(uploaded, list) or len(uploaded) > 5:
                return self._json(400, {"error": "Adjuntá hasta cinco archivos."})
            files = [(str(f["name"]), str(f["mime"]), base64.b64decode(f["data"], validate=True))
                     for f in uploaded]
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return self._json(400, {"error": "No pude leer el pedido o sus adjuntos."})
        try:
            if api_request:
                result = deal_hunter.run_live(
                    text, sender=self._sender(), attachments=files, comparison_currency=comparison_currency,
                    **options,
                )
            else:
                result = deal_hunter.run(
                    text, sender=self._sender(), load_attachments=(lambda: files) if files else None,
                    **({"comparison_revision": revision} if revision else {}), **options,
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
