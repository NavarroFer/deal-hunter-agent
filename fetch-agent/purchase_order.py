"""
Purchase order (HTML) and delivery through Resend.

The agent is public, so it never emails an arbitrary address taken from a chat:
  PO_TEST_RECIPIENT      every order goes to this inbox (demo mode)
  PO_ALLOWED_RECIPIENTS  comma list of addresses or @domains that may receive orders
"""

from __future__ import annotations

import base64
import hashlib
import html
import http.client
import json
import os
import secrets
import time
import urllib.error
import urllib.request
from datetime import date

from quotes import DEFAULT_IVA, EMAIL, Quote

RESEND_URL = "https://api.resend.com/emails"
_MAX_PER_SENDER_HOUR = 3
_MAX_PER_DAY = 20
_sends: list[tuple[float, str]] = []


class SendError(Exception):
    """A message that is safe to show in the chat.

    http_status and error_type are safe to log. The message is not: a Resend
    body can name the account owner's address.
    """

    def __init__(self, message: str, *, http_status: int | None = None, error_type: str | None = None) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.error_type = error_type


def reset_limits() -> None:
    _sends.clear()


def money(amount: float, currency: str) -> str:
    text = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{currency} {text}"


def recipient_for(supplier_email: str) -> tuple[str, bool]:
    """(address that will really receive the order, is it the test inbox). '' if not allowed."""
    test = os.getenv("PO_TEST_RECIPIENT", "").strip()
    if test:
        return (test, True) if EMAIL.fullmatch(test) else ("", True)
    email = supplier_email.lower()
    if not EMAIL.fullmatch(email):
        return "", False
    for entry in os.getenv("PO_ALLOWED_RECIPIENTS", "").lower().split(","):
        entry = entry.strip()
        if entry and (email == entry or (entry.startswith("@") and email.endswith(entry))):
            return supplier_email, False
    return "", False


def mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def new_number(today: date) -> str:
    return f"OC-{today:%Y%m%d}-{secrets.token_hex(3).upper()}"


def render(number: str, today: date, buyer: str, need: str, quote: Quote, currency: str) -> str:
    e = lambda value: html.escape(str(value))
    rows = quote.items or [{"description": need, "quantity": None, "unit_price": None}]
    body = "".join(
        f"<tr><td>{e(r.get('description') or need)}</td><td>{e(f'{r['quantity']:g}' if r.get('quantity') else '-')}</td>"
        f"<td>{e(money(r['unit_price'], currency) if r.get('unit_price') else '-')}</td></tr>"
        for r in rows
    )
    rate = quote.iva_rate if quote.iva_rate is not None else DEFAULT_IVA
    total = quote.total
    if quote.iva_included is None:
        totals = [("Total presupuestado", money(total, currency)),
                  ("IVA", "No especificado en el presupuesto; confirmar")]
    else:
        net = total / (1 + rate) if quote.iva_included else total
        totals = [("Subtotal", money(net, currency)), (f"IVA {rate:.1%}", money(net * rate, currency)),
                  ("Total", money(net * (1 + rate), currency))]
    conditions = [
        ("Entrega", f"{quote.delivery_days} días" if quote.delivery_days is not None else "A confirmar"),
        ("Pago", quote.payment or "A confirmar"),
        ("Validez del presupuesto", quote.validity or "No indicada"),
    ]
    pairs = lambda data: "".join(f"<p><b>{e(k)}:</b> {e(v)}</p>" for k, v in data)
    return (
        "<!doctype html><html lang='es'><meta charset='utf-8'><body style='font-family:sans-serif'>"
        f"<h1>Orden de compra {e(number)}</h1>"
        + pairs([("Fecha", f"{today:%d/%m/%Y}"), ("Comprador", buyer), ("Proveedor", quote.supplier),
                 ("Email del proveedor", quote.email or "No indicado")])
        + "<table border='1' cellpadding='6' style='border-collapse:collapse'>"
        f"<tr><th>Ítem</th><th>Cantidad</th><th>Precio unitario</th></tr>{body}</table>"
        + pairs(totals) + "<h2>Condiciones</h2>" + pairs(conditions)
        + "<p style='color:#555'>Generada por Deal Hunter Agent.</p></body></html>"
    )


def build_message(number: str, supplier: str, to: str, order_html: str) -> dict:
    return {
        "from": os.getenv("PO_FROM_EMAIL", "").strip() or "Deal Hunter Agent <onboarding@resend.dev>",
        "to": [to],
        "subject": f"Orden de compra {number} - {supplier}",
        "html": order_html,
        "attachments": [{"filename": f"{number}.html",
                         "content": base64.b64encode(order_html.encode("utf-8")).decode("ascii")}],
    }


def send(message: dict, number: str, sender: str, timeout: float) -> str:
    """Return Resend's email id, or raise SendError."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    if not api_key:
        raise SendError("No se envió: falta RESEND_API_KEY en el .env del agente.")
    now = time.monotonic()
    _sends[:] = [(t, s) for t, s in _sends if now - t < 86_400]
    if (len(_sends) >= _MAX_PER_DAY
            or sum(s == sender and now - t < 3600 for t, s in _sends) >= _MAX_PER_SENDER_HOUR):
        raise SendError("No se envió: se alcanzó el límite de envíos. Probá más tarde.")

    payload = json.dumps(message).encode("utf-8")
    request = urllib.request.Request(
        RESEND_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "deal-hunter-agent/1.0",
            # A retry of the same order is not delivered twice.
            "Idempotency-Key": f"{number}-{hashlib.sha256(payload).hexdigest()[:16]}",
        },
        method="POST",
    )
    request.add_unredirected_header("Authorization", f"Bearer {api_key}")
    _sends.append((now, sender))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            email_id = json.loads(response.read().decode("utf-8")).get("id")
    except urllib.error.HTTPError as exc:
        # The response body can name the account owner's address, so it is not shown.
        raise SendError(
            f"No se envió: Resend respondió HTTP {exc.code}. Revisá la API key y el remitente "
            "(con onboarding@resend.dev solo podés enviar a tu propia casilla).",
            http_status=exc.code,
        ) from exc
    except (OSError, http.client.HTTPException, ValueError, AttributeError) as exc:
        raise SendError(
            f"No pude confirmar el envío ({type(exc).__name__}). Respondé «confirmo» para "
            "reintentar: usa la misma orden, así no se duplica.",
            error_type=type(exc).__name__,
        ) from exc
    if not isinstance(email_id, str) or not email_id:
        raise SendError("Resend no devolvió un ID de envío. Respondé «confirmo» para reintentar.")
    return email_id
