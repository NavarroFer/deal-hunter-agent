"""Text from quote links (HTTPS only) and chat attachments."""

from __future__ import annotations

import csv
import html
import http.client
import io
import ipaddress
import re
import time
from datetime import date, datetime
from typing import Iterable
from urllib.parse import unquote, urljoin, urlsplit

MAX_BYTES = 2_000_000
MAX_CHARS = 6_000
MAX_DOCUMENT_BYTES = 10_000_000
MAX_DOCUMENT_CHARS = 80_000
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_XLS_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
_ASI_UPLOAD_PATH = re.compile(r"/fetch-ai/(?:image|raw)/upload/[^\s]+")


class QuoteDownloadError(ValueError):
    """A download failure whose message is safe to return to the chat."""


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


def is_png(name: str, mime_type: str, data: bytes) -> bool:
    mime = (mime_type or "").partition(";")[0].strip().lower()
    return name.lower().endswith(".png") or mime == "image/png" or data.startswith(_PNG_SIGNATURE)


def is_excel(name: str, mime_type: str, data: bytes) -> bool:
    """True for a binary .xls/.xlsx. Converted browser text keeps the .xlsx name."""
    name_lower = name.lower()
    mime = (mime_type or "").partition(";")[0].strip().lower()
    if name_lower.endswith(".csv"):
        return False
    if name_lower.endswith(".xls") or data.startswith(_XLS_SIGNATURE):
        return True
    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return (name_lower.endswith(".xlsx") or mime == xlsx_mime) and data.startswith(b"PK")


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
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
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


def _pdf_text_or_ocr(name: str, data: bytes) -> str:
    from pypdf import PdfReader
    from pdf_to_markdown import parse_uploaded_document

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("el PDF tiene contraseña")
        pages = [(page.extract_text(extraction_mode="layout") or "").strip() for page in reader.pages]
        needs_ocr = any(not text and len(page.images) for text, page in zip(pages, reader.pages))
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("no pude abrir el PDF") from exc
    if needs_ocr or not any(pages):
        return parse_uploaded_document(name, data, "application/pdf")
    return "\n\n".join(f"Página {i}\n{text}" for i, text in enumerate(pages, 1) if text)


def _spreadsheet_text(sheets: Iterable[tuple[str, Iterable]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    for name, rows in sheets:
        writer.writerow((f"Hoja: {name}",))
        for row in rows:
            if not any(value is not None and value != "" for value in row):
                continue
            writer.writerow(value.isoformat() if isinstance(value, (date, datetime)) else value for value in row)
            if output.tell() > MAX_DOCUMENT_CHARS:
                raise ValueError("la planilla supera el límite de texto. Dividila en archivos más chicos")
    return output.getvalue()


def _read_excel(data: bytes, legacy: bool) -> str:
    try:
        if legacy:
            import xlrd
            workbook = xlrd.open_workbook(file_contents=data, on_demand=True)
            try:
                return _spreadsheet_text((sheet.name, (sheet.row_values(i) for i in range(sheet.nrows)))
                                         for sheet in workbook.sheets())
            finally:
                workbook.release_resources()
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
        try:
            return _spreadsheet_text((sheet.title, sheet.values) for sheet in workbook.worksheets)
        finally:
            workbook.close()
    except ImportError as exc:
        raise ValueError("falta instalar el lector de Excel del agente") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("no pude abrir la planilla de Excel") from exc


def document_to_text(name: str, mime_type: str, data: bytes) -> str:
    """Read the full document for the chat, or report an explicit processing limit."""
    if not data or len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("el archivo está vacío o supera los 10 MB")
    name_lower = name.lower()
    mime = (mime_type or "").partition(";")[0].strip().lower()
    if is_pdf(name, mime, data):
        text = _pdf_text_or_ocr(name, data)
    elif name_lower.endswith(".png") or mime == "image/png" or data.startswith(_PNG_SIGNATURE):
        from pdf_to_markdown import parse_uploaded_document
        if not data.startswith(_PNG_SIGNATURE):
            raise ValueError("el archivo no es un PNG válido")
        text = parse_uploaded_document(name, data, "image/png")
    elif name_lower.endswith(".xls") or data.startswith(_XLS_SIGNATURE):
        text = _read_excel(data, legacy=True)
    elif name_lower.endswith(".xlsx") or mime == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
        text = _read_excel(data, legacy=False)
    else:
        if name_lower.endswith((".csv", ".txt", ".md")) or mime == "application/vnd.ms-excel":
            mime = "text/plain"
        text = to_text(data, mime, max_chars=None)
    if not text.strip():
        raise ValueError("el archivo no contiene texto legible")
    if len(text) > MAX_DOCUMENT_CHARS:
        raise ValueError("el documento supera el límite de texto. Dividilo en archivos más chicos")
    return text.strip()


def is_asi_attachment(url: object) -> bool:
    if not isinstance(url, str) or not url.startswith("https://res.cloudinary.com/"):
        return False
    parts = urlsplit(url)
    path = unquote(parts.path)
    return bool(_ASI_UPLOAD_PATH.fullmatch(path) and ".." not in path.split("/") and "\\" not in path)


def download_asi_attachment(url: str, timeout: float = 10.0) -> tuple[str, str, bytes]:
    if not is_asi_attachment(url):
        raise QuoteDownloadError("El enlace del adjunto de ASI:One tiene un formato desconocido.")
    parts = urlsplit(url)
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    deadline = time.monotonic() + timeout
    connection = _PublicHTTPSConnection("res.cloudinary.com", timeout=timeout)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status != 200:
            raise QuoteDownloadError(f"ASI:One devolvió HTTP {response.status}.")
        data = bytearray()
        while chunk := response.read1(65_536):
            data.extend(chunk)
            if len(data) > MAX_DOCUMENT_BYTES:
                raise QuoteDownloadError("El archivo supera los 10 MB.")
            if time.monotonic() > deadline:
                raise QuoteDownloadError("Se agotó el tiempo de descarga.")
        return unquote(parts.path.rsplit("/", 1)[-1]), response.headers.get("Content-Type", ""), bytes(data)
    except (OSError, http.client.HTTPException) as exc:
        raise QuoteDownloadError(f"No pude abrir el adjunto de ASI:One ({type(exc).__name__}).") from None
    finally:
        connection.close()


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
