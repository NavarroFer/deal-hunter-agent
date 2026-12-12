"""
Purchase order (HTML mail + PDF) and delivery through Resend.

The mail and the PDF use the landing's Panel palette: zinc ink, orange header,
white card, peach total. The agent is public, so it never emails an arbitrary
address taken from a chat:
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

from fpdf import FPDF
from fpdf.enums import Align, MethodReturnValue

from quotes import DEFAULT_IVA, EMAIL, Quote

# Same tokens as landing/app/globals.css (theme Panel).
_INK = (24, 24, 27)
_MUTED = (82, 82, 91)
_LINE = (228, 228, 231)
_BG = (244, 244, 245)
_SOFT = (250, 250, 250)
_POP = (255, 90, 31)
_ACCENT = (194, 65, 12)
_WIN = (255, 232, 221)
_WHITE = (255, 255, 255)
_FONT = "'Manrope', 'Segoe UI', system-ui, sans-serif"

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


def _hx(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _view(number: str, today: date, buyer: str, need: str, quote: Quote, currency: str) -> dict:
    rows = quote.items or [{"description": need, "quantity": None, "unit_price": None}]
    rate = quote.iva_rate if quote.iva_rate is not None else DEFAULT_IVA
    total = quote.total
    if quote.iva_included is None:
        totals = [("Total presupuestado", money(total, currency)),
                  ("IVA", "No especificado en el presupuesto; confirmar")]
    else:
        net = total / (1 + rate) if quote.iva_included else total
        totals = [("Subtotal", money(net, currency)), (f"IVA {rate:.1%}", money(net * rate, currency)),
                  ("Total", money(net * (1 + rate), currency))]
    return {
        "number": number,
        "date": f"{today:%d/%m/%Y}",
        "buyer": buyer,
        "supplier": quote.supplier,
        "email": quote.email or "No indicado",
        "rows": [(
            r.get("description") or need,
            f"{r['quantity']:g}" if r.get("quantity") else "-",
            money(r["unit_price"], currency) if r.get("unit_price") else "-",
        ) for r in rows],
        "totals": totals,
        "conditions": [
            ("Entrega", f"{quote.delivery_days} días" if quote.delivery_days is not None else "A confirmar"),
            ("Pago", quote.payment or "A confirmar"),
            ("Validez del presupuesto", quote.validity or "No indicada"),
        ],
    }


def _html(view: dict) -> str:
    e = lambda value: html.escape(str(value))
    ink, muted, line, bg, soft = _hx(_INK), _hx(_MUTED), _hx(_LINE), _hx(_BG), _hx(_SOFT)
    pop, accent, win, white = _hx(_POP), _hx(_ACCENT), _hx(_WIN), _hx(_WHITE)
    font = f"font-family:{_FONT};"
    meta = [
        ("Fecha", view["date"]), ("Comprador", view["buyer"]),
        ("Proveedor", view["supplier"]), ("Email del proveedor", view["email"]),
    ]

    def pair(label: str, value: str) -> str:
        return (
            "<td width='50%' valign='top' style='padding:10px 12px;'>"
            f"<p style='margin:0;{font}font-size:12px;line-height:1.3;color:{muted};'>{e(label)}</p>"
            f"<p style='margin:2px 0 0;{font}font-size:15px;line-height:1.35;font-weight:700;color:{ink};'>{e(value)}</p>"
            "</td>"
        )

    meta_rows = "".join(f"<tr>{pair(*meta[i])}{pair(*meta[i + 1])}</tr>" for i in (0, 2))
    head = (
        "<tr>"
        f"<th align='left' style='padding:8px 8px 8px 0;{font}font-size:12px;font-weight:700;color:{muted};"
        f"border-bottom:1px solid {line};'>Ítem</th>"
        f"<th align='right' style='padding:8px;{font}font-size:12px;font-weight:700;color:{muted};"
        f"border-bottom:1px solid {line};'>Cantidad</th>"
        f"<th align='right' style='padding:8px 0 8px 8px;{font}font-size:12px;font-weight:700;color:{muted};"
        f"border-bottom:1px solid {line};'>Precio unitario</th>"
        "</tr>"
    )
    body = "".join(
        "<tr>"
        f"<td style='padding:12px 8px 12px 0;{font}font-size:15px;font-weight:700;color:{ink};"
        f"border-bottom:1px solid {line};'>{e(desc)}</td>"
        f"<td align='right' style='padding:12px 8px;{font}font-size:15px;color:{ink};"
        f"border-bottom:1px solid {line};'>{e(qty)}</td>"
        f"<td align='right' style='padding:12px 0 12px 8px;{font}font-size:15px;color:{ink};"
        f"border-bottom:1px solid {line};'>{e(price)}</td>"
        "</tr>"
        for desc, qty, price in view["rows"]
    )
    totals = "".join(
        "<tr><td style='padding:4px 16px 4px 0;{font}font-size:14px;color:{muted};'>{label}</td>"
        "<td align='right' style='padding:4px 0;{font}font-size:{size};font-weight:{weight};color:{color};'>{value}</td></tr>"
        .format(
            font=font, muted=muted, label=e(label), value=e(value),
            size="20px" if label.startswith("Total") else "14px",
            weight="800" if label.startswith("Total") else "600",
            color=accent if label.startswith("Total") else ink,
        )
        for label, value in view["totals"]
    )
    conditions = "".join(
        "<tr><td style='padding:6px 16px 6px 0;{font}font-size:13px;color:{muted};white-space:nowrap;'>{label}</td>"
        "<td style='padding:6px 0;{font}font-size:15px;font-weight:700;color:{ink};'>{value}</td></tr>"
        .format(font=font, muted=muted, ink=ink, label=e(label), value=e(value))
        for label, value in view["conditions"]
    )
    total_value = next(value for label, value in view["totals"] if label.startswith("Total"))
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orden de compra {e(view["number"])}</title>
</head>
<body style="margin:0;padding:0;background:{bg};">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;">Orden {e(view["number"])} para {e(view["supplier"])}. Total {e(total_value)}.</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{bg};">
<tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:100%;max-width:600px;background:{white};border:1px solid {line};border-radius:22px;overflow:hidden;">
<tr><td style="background:{pop};padding:28px 32px 24px;">
<p style="margin:0;{font}font-size:22px;line-height:1.1;font-weight:800;letter-spacing:-0.03em;color:{white};">Deal Hunter</p>
<p style="margin:8px 0 0;{font}font-size:14px;line-height:1.3;font-weight:600;color:{white};">Orden de compra</p>
</td></tr>
<tr><td style="padding:28px 32px 8px;">
<h1 style="margin:0;{font}font-size:28px;line-height:1.1;font-weight:800;letter-spacing:-0.035em;color:{ink};">{e(view["number"])}</h1>
<p style="margin:10px 0 0;{font}font-size:16px;line-height:1.5;color:{muted};">Para {e(view["supplier"])}. El detalle también va en el PDF adjunto.</p>
</td></tr>
<tr><td style="padding:8px 26px 8px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{soft};border-radius:14px;">
{meta_rows}
</table>
</td></tr>
<tr><td style="padding:20px 32px 4px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">{head}{body}</table>
</td></tr>
<tr><td style="padding:12px 32px 8px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{win};border-radius:14px;">
<tr><td style="padding:14px 18px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{totals}</table>
</td></tr>
</table>
</td></tr>
<tr><td style="padding:16px 32px 28px;">
<p style="margin:0 0 8px;{font}font-size:13px;font-weight:800;letter-spacing:-0.02em;color:{ink};">Condiciones</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{conditions}</table>
</td></tr>
<tr><td style="background:{ink};padding:16px 32px;">
<p style="margin:0;{font}font-size:13px;line-height:1.4;font-weight:600;color:{white};">Generada por Deal Hunter.</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""


class _OrderPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(*_BG)
        self.rect(0, 0, self.w, self.h, "F")
        self.set_fill_color(*_WHITE)
        self.rect(12, 12, self.w - 24, self.h - 32, "F")
        top = 46 if self.page_no() == 1 else 20
        self.set_top_margin(top)
        if self.page_no() != 1:
            return
        self.set_fill_color(*_POP)
        self.rect(12, 12, self.w - 24, 26, "F")
        self.set_text_color(*_WHITE)
        self.set_font("Helvetica", "B", 16)
        self.set_xy(18, 16)
        self.cell(self.epw, 7, "Deal Hunter")
        self.set_font("Helvetica", "", 10)
        self.set_xy(18, 24)
        self.cell(self.epw, 6, "Orden de compra")
        self.set_xy(self.l_margin, 44)

    def footer(self) -> None:
        self.set_fill_color(*_INK)
        self.rect(0, self.h - 12, self.w, 12, "F")
        self.set_xy(16, self.h - 9)
        self.set_text_color(*_WHITE)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 5, "Generada por Deal Hunter.")


def _lines(pdf: FPDF, text: str, width: float) -> list[str]:
    lines = pdf.multi_cell(width, 5, text, dry_run=True, output=MethodReturnValue.LINES)
    return lines or [""]


def _block(pdf: FPDF, columns: list[tuple[str, float, str]], *, size: float, style: str, color: tuple[int, int, int],
           fill: tuple[int, int, int] | None = None, rule: bool = True) -> None:
    pdf.set_font("Helvetica", style, size)
    wrapped = [_lines(pdf, text, width) for text, width, _align in columns]
    height = max(len(lines) for lines in wrapped) * 5 + 4
    if pdf.get_y() + height > pdf.h - pdf.b_margin:
        pdf.add_page()
    x0, y0 = pdf.l_margin, pdf.get_y()
    if fill:
        pdf.set_fill_color(*fill)
        pdf.rect(x0, y0, sum(width for _, width, _ in columns), height, "F")
    pdf.set_text_color(*color)
    x = x0
    for lines, (_text, width, align) in zip(wrapped, columns):
        pdf.set_xy(x, y0 + 2)
        pdf.multi_cell(width, 5, "\n".join(lines), align=align)
        x += width
    if rule:
        pdf.set_draw_color(*_LINE)
        pdf.line(x0, y0 + height, x0 + sum(width for _, width, _ in columns), y0 + height)
    pdf.set_xy(x0, y0 + height)


def _pdf(view: dict) -> bytes:
    pdf = _OrderPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_margins(18, 46, 18)
    pdf.set_title(view["number"])
    pdf.set_author("Deal Hunter")
    pdf.add_page()
    pdf.set_text_color(*_INK)
    pdf.set_font("Helvetica", "B", 22)
    pdf.cell(0, 10, view["number"], new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(*_MUTED)
    pdf.cell(0, 7, f"Para {view['supplier']}.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    width = pdf.epw / 2
    meta = [("Fecha", view["date"]), ("Comprador", view["buyer"]),
            ("Proveedor", view["supplier"]), ("Email del proveedor", view["email"])]
    y = pdf.get_y()
    pdf.set_fill_color(*_SOFT)
    pdf.rect(pdf.l_margin, y, pdf.epw, 28, "F")
    for index, (label, value) in enumerate(meta):
        col, row = index % 2, index // 2
        pdf.set_xy(pdf.l_margin + 4 + col * width, y + 3 + row * 13)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*_MUTED)
        pdf.cell(width - 8, 4, label)
        pdf.set_xy(pdf.l_margin + 4 + col * width, y + 7 + row * 13)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(*_INK)
        pdf.cell(width - 8, 5, value)
    pdf.set_y(y + 34)
    usable = pdf.epw
    columns = [usable * 0.56, usable * 0.16, usable * 0.28]
    _block(pdf, [
        ("Ítem", columns[0], Align.L),
        ("Cantidad", columns[1], Align.R),
        ("Precio unitario", columns[2], Align.R),
    ], size=8, style="B", color=_MUTED)
    for desc, qty, price in view["rows"]:
        _block(pdf, [
            (desc, columns[0], Align.L),
            (qty, columns[1], Align.R),
            (price, columns[2], Align.R),
        ], size=11, style="", color=_INK)
    pdf.ln(4)
    for label, value in view["totals"]:
        highlight = label.startswith("Total")
        _block(pdf, [
            (label, usable * 0.62, Align.L),
            (value, usable * 0.38, Align.R),
        ], size=12 if highlight else 10, style="B", color=_ACCENT if highlight else _INK,
           fill=_WIN if highlight else None, rule=not highlight)
    pdf.ln(6)
    pdf.set_text_color(*_INK)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, "Condiciones", new_x="LMARGIN", new_y="NEXT")
    for label, value in view["conditions"]:
        _block(pdf, [
            (label, usable * 0.42, Align.L),
            (value, usable * 0.58, Align.L),
        ], size=11, style="", color=_INK, rule=False)
    return bytes(pdf.output())


def render(number: str, today: date, buyer: str, need: str, quote: Quote, currency: str) -> str:
    return _html(_view(number, today, buyer, need, quote, currency))


def compose(number: str, today: date, buyer: str, need: str, quote: Quote, currency: str) -> tuple[str, bytes]:
    view = _view(number, today, buyer, need, quote, currency)
    return _html(view), _pdf(view)


def build_message(number: str, supplier: str, to: str, order_html: str, order_pdf: bytes) -> dict:
    return {
        "from": os.getenv("PO_FROM_EMAIL", "").strip() or "Deal Hunter Agent <onboarding@resend.dev>",
        "to": [to],
        "subject": f"Orden de compra {number} - {supplier}",
        "html": order_html,
        "attachments": [{
            "filename": f"{number}.pdf",
            "content": base64.b64encode(order_pdf).decode("ascii"),
            "content_type": "application/pdf",
        }],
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
