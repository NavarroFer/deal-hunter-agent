"""Parse, normalize and score supplier quotes. No network here: all math is in code."""

from __future__ import annotations

import csv
import io
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from statistics import median

DEFAULT_IVA = 0.21
WEIGHTS = {"precio": 50, "plazo": 25, "pago": 15, "completitud": 10}
PRIORITIES = {
    "balanced": WEIGHTS,
    "price": dict(zip(WEIGHTS, (100, 0, 0, 0))),
    "delivery": dict(zip(WEIGHTS, (0, 100, 0, 0))),
}


def priority_weights(preference: object = None) -> dict[str, int]:
    """Resolve a preset or validate custom weights totaling 100 points."""
    if preference is None:
        return WEIGHTS.copy()
    if isinstance(preference, str) and preference in PRIORITIES:
        return PRIORITIES[preference].copy()
    if isinstance(preference, dict) and preference.keys() == WEIGHTS.keys():
        if all(type(value) is int and 0 <= value <= 100 for value in preference.values()):
            if sum(preference.values()) == 100:
                return {name: preference[name] for name in WEIGHTS}
    raise ValueError("Elegí una prioridad válida o repartí 100 puntos entre los criterios.")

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


def prompt_weights(need: str) -> dict[str, int]:
    request = plain(need)
    price = re.search(r"\b(?:prioriza (?:el )?precio|no tengo apuro|puedo esperar|"
                      r"prioritize (?:the )?price|not in a (?:hurry|rush))\b", request)
    delivery = re.search(r"\b(?:prioriza (?:la )?entrega|prioriza (?:el )?plazo|"
                         r"prioritize delivery|fastest delivery)\b", request)
    if bool(price) == bool(delivery):
        return WEIGHTS
    return PRIORITIES["price" if price else "delivery"]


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


def _sheet_rows(text: str) -> list[list[str]] | None:
    sample = text.lstrip("\ufeff").strip()
    first = next((line for line in sample.splitlines() if line.strip()), "")
    if first.count(";") < 2 and first.count(",") < 2:
        return None
    delimiter = ";" if first.count(";") >= first.count(",") else ","
    rows = [
        [cell.strip() for cell in row]
        for row in csv.reader(io.StringIO(sample), delimiter=delimiter)
        if any(cell.strip() for cell in row)
    ]
    return rows if len(rows) >= 3 else None


def _sheet_column(header: str) -> str | None:
    name = plain(header)
    if "alicuota" in name:
        return "iva_rate"
    if any(token in name for token in ("precio unitario", "precio por unidad", "valor por unidad", "unitario")):
        return "unit_price"
    if "importe" in name or name == "total":
        return "line_total"
    if any(token in name for token in ("proveedor", "vendido por", "empresa", "razon social")):
        return "supplier"
    if any(token in name for token in ("articulo", "descripcion", "concepto", "producto")) or name in ("item",):
        return "item"
    if any(token in name for token in ("unidad solicitada", "cantidad", "unidades")) or name in ("cant", "cant."):
        return "quantity"
    if any(token in name for token in ("entrega", "plazo", "disponible")):
        return "delivery"
    if any(token in name for token in ("pago", "condicion")):
        return "payment"
    if any(token in name for token in ("validez", "valido", "vigencia")):
        return "validity"
    return None


def _supplier_name(value: str) -> str:
    cleaned = " ".join(value.split())
    letters = [char for char in cleaned if char.isalpha()]
    if letters and all(char.isupper() for char in letters):
        return cleaned.title()
    return cleaned


def _quotes_from_sheet(text: str) -> list[Quote]:
    rows = _sheet_rows(text)
    if not rows:
        return []
    header, data = rows[0], rows[1:]
    columns = [_sheet_column(cell) for cell in header]
    if "item" not in columns or "unit_price" not in columns:
        return []
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in data:
        record: dict[str, str] = {}
        for key, cell in zip(columns, row):
            if key and cell:
                record.setdefault(key, cell)
        supplier = _supplier_name(record.get("supplier", ""))
        if supplier and record.get("item"):
            grouped.setdefault(supplier, []).append(record)
    if not grouped or len(grouped) > 5:
        return []
    price_headers = [cell for cell, key in zip(header, columns) if key == "unit_price"]
    iva_included = stated_iva("\n".join(price_headers))
    quotes = []
    for supplier, records in grouped.items():
        items = []
        for record in records:
            unit = parse_amount(record.get("unit_price"))
            if unit is None:
                continue
            items.append({
                "description": record["item"][:120],
                "quantity": parse_amount(record.get("quantity")),
                "unit_price": unit,
            })
        if not items:
            continue
        rate = parse_amount(records[0].get("iva_rate", ""))
        validity = next((record.get("validity", "") for record in records if record.get("validity")), "")
        quotes.append(Quote(
            supplier=supplier[:80],
            items=items[:20],
            currency=currency_of(" ".join(header)),
            iva_included=iva_included,
            iva_rate=rate / 100 if rate and rate > 1 else rate,
            delivery_days=parse_days(next((record.get("delivery", "") for record in records if record.get("delivery")), "")),
            payment=next((record.get("payment", "") for record in records if record.get("payment")), "")[:120],
            validity=validity[:60],
            valid_until=parse_date(validity),
            email=(EMAIL.search(text).group() if EMAIL.search(text) else ""),
        ))
    return quotes


_LAYOUT_SKIP = re.compile(
    r"^(entrega|pago|validez|vigencia|articulo|cant\b|unitario|importe|precio|total|subtotal|iva\b|"
    r"cotizacion|presupuesto|propuesta|emitida|pagina|cantidad cotizada)\b"
)
# pypdf 7 puts a table row on one line. pypdf 6 keeps description, quantity and prices apart.
_COLLAPSED_ROW = re.compile(
    r"^(?P<desc>.+?)\s+(?P<qty>\d{1,6})\s+\$\s*(?P<unit>\d[\d.]*,\d{2})\s+\$\s*\d[\d.]*,\d{2}\s*$"
)
_COLLAPSED_INDEXED = re.compile(
    r"^(?P<idx>\d{1,2})\s+\$\s*(?P<unit>\d[\d.]*,\d{2})\s*(?P<desc>.+?)\s+cantidad cotizada:\s*(?P<qty>\d+)\s*$",
    re.IGNORECASE,
)


def _money_line(line: str) -> bool:
    return bool(re.search(r"\$\s*\d", line))


def _product_line(line: str) -> bool:
    value = plain(line)
    if not re.search(r"[a-z]", value) or _money_line(line) or _LAYOUT_SKIP.match(value):
        return False
    return not (re.fullmatch(r"[a-z]{1,6}-?\d[\w-]*", value) or parse_date(line))


def _layout_company(line: str) -> bool:
    return _product_line(line) and len(line) <= 48


def _quote_from_layout(text: str) -> Quote | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    supplier = next((_supplier_name(line) for line in lines if _layout_company(line)), "")
    if not supplier:
        return None
    delivery = payment = validity = ""
    items: list[dict] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        value = plain(line)
        nxt = lines[index + 1] if index + 1 < len(lines) else ""
        if value in ("entrega", "pago", "validez") and nxt:
            target = {"entrega": "delivery", "pago": "payment", "validez": "validity"}[value]
            if target == "delivery":
                delivery = nxt
            elif target == "payment":
                payment = nxt
            else:
                validity = nxt
            index += 2
            continue
        if "entrega" in value and ":" in line and not delivery:
            delivery = line.split(":", 1)[1].strip()
        if value.startswith("pago") and not payment:
            payment = re.split(r"\s+[·•|]\s+", line, maxsplit=1)[0]
            if "vigencia" in value or "validez" in value:
                validity = validity or line
        if ("vigencia" in value or value.startswith("validez")) and not validity:
            validity = line
        collapsed = _COLLAPSED_ROW.match(line)
        indexed = _COLLAPSED_INDEXED.match(line)
        if collapsed or indexed:
            found = collapsed or indexed
            description = found.group("desc").strip()
            if _product_line(description) and _supplier_name(description) != supplier:
                items.append({
                    "description": description[:120],
                    "quantity": parse_amount(found.group("qty")),
                    "unit_price": parse_amount(found.group("unit")),
                })
                index += 1
                continue
        priced = index + 3 < len(lines) and re.fullmatch(r"\d{1,2}", line) and _money_line(lines[index + 1])
        if priced and "cantidad cotizada" in plain(lines[index + 3]):
            items.append({
                "description": lines[index + 2][:120],
                "quantity": parse_amount(lines[index + 3]),
                "unit_price": parse_amount(lines[index + 1]),
            })
            index += 4
            continue
        stacked = (
            _product_line(line)
            and _supplier_name(line) != supplier
            and index + 2 < len(lines)
            and re.fullmatch(r"\d{1,6}", lines[index + 1])
            and _money_line(lines[index + 2])
        )
        if stacked and not value.startswith(("subtotal", "total", "iva")):
            items.append({
                "description": line[:120],
                "quantity": parse_amount(lines[index + 1]),
                "unit_price": parse_amount(lines[index + 2]),
            })
            index += 4 if index + 3 < len(lines) and _money_line(lines[index + 3]) else 3
            continue
        index += 1
    items = [item for item in items if item["unit_price"]]
    if len(items) < 2:
        return None
    found_mail = EMAIL.search(text)
    return Quote(
        supplier=supplier[:80],
        items=items[:20],
        currency=currency_of(text),
        iva_included=stated_iva(text),
        delivery_days=parse_days(delivery),
        payment=payment[:120],
        validity=validity[:60],
        valid_until=parse_date(validity),
        email=found_mail.group() if found_mail else "",
    )


def quotes_from_document(text: str) -> list[Quote]:
    """One supplier price list (CSV or PDF text) that is not written as Proveedor: blocks."""
    sheet = _quotes_from_sheet(text)
    if sheet:
        return sheet
    layout = _quote_from_layout(text)
    return [layout] if layout else []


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


def score_rows(rows: list[dict], weights: dict[str, int]) -> list[dict]:
    """Score normalized, VAT-inclusive totals for both live and sample quotes."""
    lowest = min(row["total"] for row in rows)
    fastest = min((row["delivery_days"] for row in rows if row["delivery_days"] is not None), default=0)
    ranked = []
    for row in rows:
        days = row["delivery_days"]
        missing = row["missing_count"]
        parts = {
            "precio": weights["precio"] * lowest / row["total"],
            "plazo": 0.0 if days is None else weights["plazo"] * (fastest + 1) / (days + 1),
            "pago": weights["pago"] * (payment_score(row["payment"] or "") or 0.0),
            "completitud": weights["completitud"] * (10 - missing) / 10,
        }
        ranked.append({**row, "parts": parts, "score": sum(parts.values())})
    return sorted(ranked, key=lambda row: (not row["eligible"], -row["score"], row["total"]))


def quote_row(quote: Quote) -> dict:
    missing = quote.missing()
    return {
        "supplier": quote.supplier, "total": quote.comparable, "delivery_days": quote.delivery_days,
        "payment": quote.payment, "eligible": quote.eligible, "iva_included": quote.iva_included,
        "problems": ([f"falta {', '.join(missing)}"] if missing else []) + quote.warnings,
    }


def rank_quotes(quotes: list[Quote], weights: dict[str, int]) -> list[Quote]:
    rows = [{**quote_row(quote), "missing_count": len(quote.missing()), "index": index}
            for index, quote in enumerate(quotes)]
    ranked = []
    for row in score_rows(rows, weights):
        quote = quotes[row["index"]]
        quote.parts = row["parts"]
        quote.score = row["score"]
        ranked.append(quote)
    return ranked


def evaluate(quotes: list[Quote], base: str, rates: dict[str, float],
             wanted: float | None, today: date, *, weights: dict[str, int] = WEIGHTS) -> list[Quote]:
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

    typical = median(q.comparable for q in quotes)
    for q in quotes:
        if len(quotes) >= 3 and q.comparable < typical * 0.6:
            q.warnings.append("precio mucho más bajo que el resto; verificalo")
    return rank_quotes(quotes, weights)
