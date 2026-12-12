"""
Vercel entry point. Same handler as web.py, with two changes for a public URL:
any Host is accepted, and each browser gets its own sender id, so one visitor
cannot confirm another visitor's purchase order.
"""

from __future__ import annotations

import re
import secrets
import sys
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from web import Handler  # noqa: E402

_COOKIE = "dh_session"
_TOKEN = re.compile(r"[A-Za-z0-9_-]{22}")


class handler(Handler):
    def _allowed_host(self) -> bool:
        return True

    def _session(self) -> str:
        try:
            morsel = SimpleCookie(self.headers.get("Cookie", "")).get(_COOKIE)
        except CookieError:
            morsel = None
        if morsel and _TOKEN.fullmatch(morsel.value):
            return morsel.value
        return secrets.token_urlsafe(16)

    def _sender(self) -> str:
        return f"web-{self._session()}"

    def _extra_headers(self) -> list[tuple[str, str]]:
        if self.command != "GET":
            return []
        cookie = f"{_COOKIE}={self._session()}; Path=/; Max-Age=86400; HttpOnly; Secure; SameSite=Strict"
        return [("Set-Cookie", cookie)]
