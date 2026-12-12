"""Text from quote links (HTTPS only) and chat attachments."""

from __future__ import annotations

import html
import http.client
import io
import ipaddress
import re
import time
from urllib.parse import urljoin, urlsplit

MAX_BYTES = 2_000_000
MAX_CHARS = 6_000


class _PublicHTTPSConnection(http.client.HTTPSConnection):
    """Refuses to talk to private, loopback or link-local addresses."""

    def connect(self) -> None:
        super().connect()
        # Checked on the connected socket, so DNS tricks cannot swap the address afterwards.
        if not ipaddress.ip_address(self.sock.getpeername()[0]).is_global:
            self.close()
            raise ValueError("el link apunta a una red privada")


def is_pdf(name: str, mime_type: str, data: bytes) -> bool:
    mime = (mime_type or "").partition(";")[0].strip().lower()
    return name.lower().endswith(".pdf") or mime == "application/pdf" or b"%PDF-" in data[:1024]


def to_text(data: bytes, mime_type: str, *, max_chars: int | None = MAX_CHARS) -> str:
    mime = (mime_type or "").split(";")[0].strip().lower()
    if mime == "application/pdf" or data.startswith(b"%PDF"):
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("falta instalar pypdf para leer PDF") from exc
        try:
            pages = PdfReader(io.BytesIO(data)).pages
            text = "\n".join((page.extract_text() or "") for page in list(pages)[:10])
        except Exception as exc:
            raise ValueError("no pude leer el PDF") from exc
    elif mime.startswith("text/") or mime in ("", "application/json", "application/csv", "application/markdown"):
        text = data.decode("utf-8", errors="replace")
        if mime == "text/html":
            text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
            text = re.sub(r"(?i)<(br|/p|/tr|/li|/div|/h\d)[^>]*>", "\n", text)
            text = re.sub(r"(?i)</t[dh]>", "; ", text)
            text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    else:
        raise ValueError(f"formato no soportado ({mime}); usá texto, CSV o PDF")
    if not text.strip():
        raise ValueError("el archivo no tiene texto (¿es una imagen escaneada?)")
    return text.strip()[:max_chars]


def fetch_link(url: str, timeout: float = 3.0) -> str:
    deadline = time.monotonic() + timeout
    for _redirect in range(3):
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443):
            raise ValueError("solo acepto links https")
        connection = _PublicHTTPSConnection(parts.hostname, timeout=timeout)
        try:
            path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
            connection.request("GET", path, headers={"User-Agent": "deal-hunter-agent/1.0"})
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                url = urljoin(url, response.headers.get("Location", ""))
                continue
            if response.status != 200:
                raise ValueError(f"el link respondió HTTP {response.status}")
            data = bytearray()
            while chunk := response.read1(65_536):
                data += chunk
                if len(data) > MAX_BYTES or time.monotonic() > deadline:
                    raise ValueError("el link es demasiado grande o lento")
            return to_text(bytes(data), response.headers.get("Content-Type", ""))
        except (OSError, http.client.HTTPException) as exc:
            raise ValueError(f"no pude abrir el link ({type(exc).__name__})") from exc
        finally:
            connection.close()
    raise ValueError("el link redirige demasiadas veces")
