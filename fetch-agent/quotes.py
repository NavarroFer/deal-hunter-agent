"""Parse, normalize and score supplier quotes. No network here: all math is in code."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from statistics import median

DEFAULT_IVA = 0.21
WEIGHTS = {"precio": 50, "plazo": 25, "pago": 15, "completitud": 10}

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_FIELDS = {
    "proveedor": "supplier", "item": "item", "producto": "item", "descripcion": "item",
    "cantidad": "quantity", "precio unitario": "unit_price", "unitario": "unit_price",
    "precio": "unit_price", "total": "total", "precio total": "total", "moneda": "currency",
    "iva": "iva", "entrega": "delivery", "plazo de entrega": "delivery", "plazo": "delivery",
    "pago": "payment", "condiciones de pago": "payment", "condicion de pago": "payment",
    "forma de pago": "payment", "validez": "validity", "valido hasta": "validity",
    "email": "email", "mail": "email", "correo": "email", "contacto": "email",
}


@dataclass
class Quote:
    supplier: str
    items: list[dict] = field(default_factory=list)  # description, quantity, unit_price
    total: float | None = None
    currency: str | None = None
    iva_included: bool | None = None
    iva_rate: float | None = None
    delivery_days: int | None = None
    payment: str = ""
    validity: str = ""
    valid_until: date | None = None
    email: str = ""
    warnings: list[str] = field(default_factory=list)
    # Filled by evaluate()
    comparable: float = 0.0
    score: float = 0.0
    parts: dict[str, float] = field(default_factory=dict)
    eligible: bool = True

    def is_complete(self) -> bool:
        priced = self.total is not None or any(i.get("unit_price") for i in self.items)
        return bool(priced and self.delivery_days is not None and self.payment and self.email)

    def missing(self) -> list[str]:
        checks = {
            "ítems": self.items,
            "cantidades": any(i.get("quantity") for i in self.items),
            "precio unitario": any(i.get("unit_price") for i in self.items),
            "total": self.total is not None,
            "moneda": self.currency,
            "plazo de entrega": self.delivery_days is not None,
            "condiciones de pago": self.payment,
            "validez": self.validity,
            "email": self.email,
        }
        return [name for name, value in checks.items() if not value]


def plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def parse_amount(value: object) -> float | None:
    """Accepts 1.234,56 / 1,234.56 / $ 4.500 and plain numbers."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if math.isfinite(value) and value > 0 else None
    found = re.search(r"\d[\d.,]*", str(value or ""))
    if not found:
        return None
    text = found.group().rstrip(".,")
    if "." in text and "," in text:
        decimal = "." if text.rfind(".") > text.rfind(",") else ","
        text = text.replace("," if decimal == "." else ".", "").replace(decimal, ".")
    elif re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", text):
        text = re.sub(r"[.,]", "", text)
    else:
        text = text.replace(",", ".")
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) and number > 0 else None


def _amounts_in(text: str) -> set[float]:
    """Every number written in the quote. Commas also split, for comma-separated files."""
    pieces = (p for token in re.findall(r"\d[\d.,]*", text) for p in (token, *token.split(",")))
    return {amount for amount in map(parse_amount, pieces) if amount is not None}


def _as_written(amount: float | None, written: set[float]) -> float | None:
    """Undo a thousands separator read as a decimal point: 5.2 for a quote that says 5.200."""
    if amount is None or amount in written:
        return amount
    scaled = round(amount * 1000, 2)
    return scaled if scaled in written else amount


def currency_of(text: str) -> str | None:
    if re.search(r"USD|US\$|U\$S|d[oó]lar", text, re.IGNORECASE):
        return "USD"
    if re.search(r"EUR|€|\beuros?\b", text, re.IGNORECASE):
        return "EUR"
    if re.search(r"ARS|\$|\bpesos?\b", text, re.IGNORECASE):
        return "ARS"
    return None


def parse_days(text: str) -> int | None:
    value = plain(text)
    if "inmediat" in value:
        return 0
    numbers = [int(n) for n in re.findall(r"\d{1,4}", value)]
    if not numbers:
        return None
    amount = max(numbers)
    if re.search(r"\b(hs|horas?|h)\b", value):
        return math.ceil(amount / 24)
    if "semana" in value:
        return amount * 7
    if re.search(r"\bmes(es)?\b", value):
        return amount * 30
    return amount


def parse_date(text: str) -> date | None:
    found = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if found:
        year, month, day = (int(g) for g in found.groups())
    else:
        found = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)
        if not found:
            return None
        day, month, year = (int(g) for g in found.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def payment_score(text: str) -> float | None:
    """0..1. Paying later is better for the buyer."""
    value = plain(text)
    if re.search(r"anticip|adelant|prepago", value):
        percent = re.search(r"(\d{1,3})\s*%", value)
        return 0.3 if percent and int(percent.group(1)) < 100 else 0.0
    days = re.search(r"((?:\d{1,3}\s*/\s*)*\d{1,3})\s*dias", value)
    if days:
        terms = [int(n) for n in re.findall(r"\d+", days.group(1))]
        return 0.6 + min(sum(terms) / len(terms), 60) / 60 * 0.4
    if re.search(r"contado|contra ?entrega|efectivo|transferencia", value):
        return 0.6
    return None


def _iva_flag(text: str) -> bool | None:
    value = plain(text)
    if re.search(r"(\+|mas|sin)\s*iva|iva\s*:?\s*(no incluido|discriminado|aparte|no\b)", value):
        return False
    if re.search(r"iva\s*:?\s*incluido|con iva|precios? finale?s?|iva\s*:\s*(si|incl)", value):
        return True
    return None


_NET = re.compile(r"(?:\+|\bmas|\bsin|\bantes de)\s*(?:el )?iva\b|\bno incluyen? (?:el )?iva\b"
                  r"|\biva\s*:?\s*(?:no\b|aparte|discriminado)")
_GROSS = re.compile(r"\bcon iva\b|(?<!no )\bincluyen? (?:el )?iva\b|\biva\s*:?\s*(?:incl|si\b)")
_PRICE_WORD = re.compile(r"precio|unitario|unidad|valor|importe|monto")


def stated_iva(text: str) -> bool | None:
    """Whether the quote says its prices include VAT. None when it is silent or says both."""
    lines = plain(text).splitlines()
    prices = [line for line in lines if _PRICE_WORD.search(line) and "total" not in line]
    # Lines about prices decide. A grand total "con IVA" says nothing about the unit prices.
    for group in (prices, [line for line in lines if "total" not in line]):
        net = any(_NET.search(line) for line in group)
        gross = any(_GROSS.search(line) for line in group)
        if net or gross:
            return None if net and gross else gross
    return None


def _quote_from_block(block: str) -> Quote | None:
    values: dict[str, list[str]] = {}
    for segment in re.split(r"[\n;]", block):
        found = re.match(r"^[\s>*•-]*([^:]{2,30}?)\**\s*:\s*(.+)$", segment)
        if found:
            key = _FIELDS.get(plain(found.group(1)).strip(" *."))
            if key:
                values.setdefault(key, []).append(found.group(2).strip(" *|"))
    first = lambda key: values.get(key, [""])[0]
    if not first("supplier"):
        return None

    items = []
    for line in values.get("item", []):
        cells = [c.strip() for c in line.split("|") if c.strip()]
        if not cells:
            continue
        items.append({
            "description": cells[0],
            "quantity": parse_amount(cells[1] if len(cells) > 1 else first("quantity")),
            "unit_price": parse_amount(cells[2] if len(cells) > 2 else first("unit_price")),
        })
    if not items and (first("unit_price") or first("quantity")):
        items.append({"description": "", "quantity": parse_amount(first("quantity")),
                      "unit_price": parse_amount(first("unit_price"))})

    email = EMAIL.search(first("email")) or EMAIL.search(block)
    money = " ".join(values.get(k, [""])[0] for k in ("total", "unit_price", "item"))
    rate = re.search(r"(\d{1,2}(?:[.,]\d)?)\s*%", first("iva"))
    iva_text = first("iva")
    return Quote(
        supplier=first("supplier")[:80],
        items=items[:20],
        total=parse_amount(first("total")),
        currency=currency_of(first("currency")) or currency_of(money),
        iva_included=_iva_flag(f"IVA: {iva_text}" if iva_text else block) if iva_text else _iva_flag(block),
        iva_rate=float(rate.group(1).replace(",", ".")) / 100 if rate else None,
        delivery_days=parse_days(first("delivery")),
        payment=first("payment")[:120],
        validity=first("validity")[:60],
        valid_until=parse_date(first("validity")),
        email=email.group() if email else "",
    )


def _table_blocks(text: str) -> list[str]:
    """Turn a markdown table with a 'Proveedor' column into one block per row."""
    rows = [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.strip().startswith("|")]
    if len(rows) < 2 or "proveedor" not in [plain(c) for c in rows[0]]:
        return []
    header = rows[0]
    return ["\n".join(f"{name}: {value}" for name, value in zip(header, row) if value)
            for row in rows[1:] if not all(set(c) <= set("-: ") for c in row)]


def split_message(text: str) -> tuple[str, list[str]]:
    """(what the buyer needs, one text block per quote)."""
    table = _table_blocks(text)
    if table:
        return text.split("|", 1)[0].strip(), table
    starts = [m.start() for m in re.finditer(r"\bproveedor\**\s*:", text, re.IGNORECASE)]
    if starts:
        ends = starts[1:] + [len(text)]
        return text[: starts[0]].strip(), [text[a:b] for a, b in zip(starts, ends)]
    header = r"(?im)^\s*(?:-{3,}|={3,}|(?:#+\s*)?(?:presupuesto|cotizaci[oó]n)\s*(?:n[°º.]?\s*)?(?:\d|[A-E]\b).*)$"
    pieces = [p.strip() for p in re.split(header, text)]
    preamble, blocks = pieces[0], [p for p in pieces[1:] if p]
    # "quote --- quote" has no preamble: the first piece is a quote unless it states a need.
    if preamble and blocks and not re.search(r"necesit|compar|quiero|compr|precis|need", plain(preamble)):
        preamble, blocks = "", [preamble, *blocks]
    if len(blocks) > 1:
        return preamble, blocks
    return text.strip(), []


def parse_blocks(blocks: list[str]) -> list[Quote]:
    return [quote for quote in map(_quote_from_block, blocks) if quote]


def requested_quantity(need: str) -> float | None:
    found = re.search(r"(?:necesit\w*|compr\w*|quiero|precis\w*|need)\D{0,25}?(\d[\d.,]*)",
                      need, re.IGNORECASE)
    return parse_amount(found.group(1)) if found else None


def quotes_from_model(
    content: str, source_text: str, documents: list[str] = (), *, max_items: int | None = 20,
) -> list[Quote]:
    """Validate the model's JSON. Amounts and emails are checked against the user's text.

    `documents` holds one text per quote. What a document says about VAT beats the model.
    """
    content = re.sub(r"<think>.*?</think>", "", content or "", flags=re.DOTALL)
    start, end = content.find("{"), content.rfind("}")
    try:
        # Keep decimals as written, so parse_amount can tell 5.200 (thousands) from 5.2.
        rows = json.loads(content[start : end + 1], parse_float=str)["quotes"]
        if start < 0 or not isinstance(rows, list):
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise ValueError("el modelo devolvió una respuesta que no puedo usar") from exc

    text = lambda value: value.strip() if isinstance(value, str) else ""
    written = _amounts_in(source_text)
    amount = lambda value: _as_written(parse_amount(value), written)
    quotes = []
    for row in rows[:5]:
        if not isinstance(row, dict) or not text(row.get("supplier")):
            continue
        items = [
            {"description": text(i.get("description"))[:120],
             "quantity": parse_amount(i.get("quantity")),
             "unit_price": amount(i.get("unit_price")),
             **({"comparison_label": label} if (label := text(i.get("comparison_label"))[:120]) else {})}
            for i in (row.get("items") if isinstance(row.get("items"), list) else [])
            if isinstance(i, dict)
        ]
        email = text(row.get("email"))
        warnings = []
        if email and (not EMAIL.fullmatch(email) or email.lower() not in source_text.lower()):
            email, warnings = "", ["el email extraído no figura en el presupuesto"]
        total = amount(row.get("total"))
        prices = [i["unit_price"] for i in items]
        # A total the quote never states was worked out by the model: the code adds it up instead.
        if total not in written and prices and all(prices):
            total = None
        if any(value is not None and value not in written for value in (total, *prices)):
            warnings.append("un monto no figura tal cual en el presupuesto; verificalo")
        days, rate = row.get("delivery_days"), parse_amount(row.get("iva_rate"))
        iva = row.get("iva_included")
        quotes.append(Quote(
            supplier=text(row.get("supplier"))[:80],
            items=items[:max_items],
            total=total,
            currency=currency_of(text(row.get("currency"))),
            iva_included=iva if isinstance(iva, bool) else None,
            iva_rate=rate / 100 if rate and rate < 50 else None,
            delivery_days=days if type(days) is int and 0 <= days < 1000 else None,
            payment=text(row.get("payment_terms"))[:120],
            validity=text(row.get("valid_until"))[:60],
            valid_until=parse_date(text(row.get("valid_until"))),
            email=email,
            warnings=warnings,
        ))
    names = [plain(quote.supplier) for quote in quotes]
    for document in documents:
        # Only a document that names a single supplier can be tied to its quote.
        found = [quote for quote, name in zip(quotes, names) if name in plain(document)]
        if len(found) == 1 and (stated := stated_iva(document)) is not None:
            found[0].iva_included = stated
    return quotes


def fill_totals(quote: Quote, wanted: float | None) -> None:
    lines = [(i.get("quantity") or wanted, i.get("unit_price")) for i in quote.items]
    computed = sum(q * p for q, p in lines) if lines and all(q and p for q, p in lines) else None
    if quote.items and wanted and any(not i.get("quantity") for i in quote.items):
        quote.warnings.append("no indica cantidad; asumí la pedida")
    # A unit price repeated as the total is not a total.
    repeated = quote.total in [price for _, price in lines]
    if quote.total is None or (computed and repeated):
        quote.total = computed
    elif computed and abs(quote.total - computed) > computed * 0.01:
        rate = quote.iva_rate if quote.iva_rate is not None else DEFAULT_IVA
        # The stated total may be on the other VAT basis than the unit prices.
        other = computed / (1 + rate) if quote.iva_included else computed * (1 + rate)
        if abs(quote.total - other) <= other * 0.01:
            quote.total = computed
        else:
            quote.warnings.append("el total no coincide con la suma de los ítems")


def comparable_amount(quote: Quote, amount: float, base: str, rates: dict[str, float]) -> float:
    rate = quote.iva_rate if quote.iva_rate is not None else DEFAULT_IVA
    factor = 1.0 if quote.iva_included else 1 + rate
    return amount * rates.get(quote.currency or base, 1.0) * factor


def evaluate(quotes: list[Quote], base: str, rates: dict[str, float],
             wanted: float | None, today: date) -> list[Quote]:
    """Score quotes that have a total. Returns them ranked, eligible ones first."""
    for q in quotes:
        rate = q.iva_rate if q.iva_rate is not None else DEFAULT_IVA
        q.comparable = comparable_amount(q, q.total, base, rates)
        if q.iva_included is None:
            q.warnings.append(f"no aclara IVA; comparé como si faltara sumar {rate:.0%}")
        if q.currency is None:
            q.warnings.append(f"no aclara moneda; asumí {base}")
        if q.valid_until and q.valid_until < today:
            q.eligible = False
            q.warnings.append(f"presupuesto vencido el {q.valid_until:%d/%m/%Y}")
        offered = sum(i.get("quantity") or 0 for i in q.items)
        if wanted and len(q.items) == 1 and offered and offered < wanted:
            q.eligible = False
            q.warnings.append(f"cotiza {offered:g} unidades y pediste {wanted:g}")
        if q.payment and payment_score(q.payment) is None:
            q.warnings.append("no reconozco la condición de pago; puntúa 0")

    lowest = min(q.comparable for q in quotes)
    days = [q.delivery_days for q in quotes if q.delivery_days is not None]
    typical = median(q.comparable for q in quotes)
    for q in quotes:
        if len(quotes) >= 3 and q.comparable < typical * 0.6:
            q.warnings.append("precio mucho más bajo que el resto; verificalo")
        q.parts = {
            "precio": WEIGHTS["precio"] * lowest / q.comparable,
            "plazo": 0.0 if q.delivery_days is None
            else WEIGHTS["plazo"] * (min(days) + 1) / (q.delivery_days + 1),
            "pago": WEIGHTS["pago"] * (payment_score(q.payment) or 0.0),
            "completitud": WEIGHTS["completitud"] * (10 - len(q.missing())) / 10,
        }
        q.score = sum(q.parts.values())
    return sorted(quotes, key=lambda q: (not q.eligible, -q.score, q.comparable))
