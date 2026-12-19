import type { Locale } from "../../lib/i18n";
import type { Reply } from "./Results";

function clean(text: string) {
  return text
    .replace(/^### .*\n+/, "")
    .replace(/(?<!\*)\*\*(?![*\s])([^*\n]+?)(?<!\s)\*\*(?!\*)/g, "$1")
    .replace(/\x60([^\x60\n]+)\x60/g, "$1")
    .replace(/^_(.+)_$/gm, "$1");
}

const labels: Record<string, string> = {
  "contado": "Payment in full",
  "contra entrega": "Payment on delivery",
  "50% anticipo": "50% up front",
  "50% anticipo y saldo contra entrega": "50% up front, balance on delivery",
  "plazo de entrega": "delivery estimate",
  "condiciones de pago": "payment terms",
  "ítems": "line items",
  "cantidades": "quantities",
  "precio unitario": "unit price",
  "total": "total amount",
  "pago": "payment terms",
  "validez": "expiration date",
  "email": "email address",
  "iva": "VAT information",
  "moneda": "currency",
  "cantidad": "quantity",
  "no indica cantidad; asumí la pedida": "Quantity was not stated. The requested quantity was assumed",
  "el total no coincide con la suma de los ítems": "The stated total differs from the sum of the line items",
  "no reconozco la condición de pago; puntúa 0": "Payment terms were not recognized and received zero points",
  "precio mucho más bajo que el resto; verificalo": "Price is much lower than the other quotes. Verify the amount",
  "un monto no figura tal cual en el presupuesto; verificalo": "An amount does not appear as stated in the quote. Verify it",
  "algunos presupuestos tienen artículos o cantidades diferentes. revisá la matriz antes de comparar los totales.": "Some quotes differ in items or quantities. Review the price table before comparing totals.",
  "el presupuesto ganador no trae email. el mail no sale, y te dejo el pdf igual.": "The recommended quote has no email address. You can download the order as a PDF.",
  "estos tres presupuestos son de prueba, con proveedores inventados.": "These three quotes are samples, with fictitious suppliers.",
  "resma a4 75g, 500 hojas": "A4 paper, 75 gsm, 500-sheet ream",
  "resma oficio 75g, 500 hojas": "Oficio paper, 75 gsm, 500-sheet ream",
  "resma a4 80g, 500 hojas": "A4 paper, 80 gsm, 500-sheet ream",
  "bolígrafo azul 1 mm": "Blue ballpoint pen, 1 mm",
  "marcador permanente negro fino": "Fine-tip black permanent marker",
  "carpeta a4 de 2 anillos": "A4 two-ring binder",
  "folios a4, pack de 100": "A4 sheet protectors, pack of 100",
  "notas adhesivas 76 x 76 mm, 100 hojas": "Sticky notes, 76 × 76 mm, 100 sheets",
  "cinta transparente 18 mm x 30 m": "Clear tape, 18 mm × 30 m",
  "broches 26/6, caja de 1000": "26/6 staples, box of 1,000",
};

const patterns: Array<[RegExp, string]> = [
  [/^transferencia a (\d+) días$/i, "Bank transfer in $1 days"],
  [/^(\d+) días$/i, "Due in $1 days"],
  [/^presupuesto vencido el (\d+)\/(\d+)\/(\d+)$/i, "Quote expired on $3-$2-$1"],
  [/^cotiza (.+) unidades y pediste (.+)$/i, "Quote covers $1 units. You requested $2"],
  [/^no aclara IVA; comparé como si faltara sumar (.+)$/i, "VAT unclear. Comparison assumes an additional $1"],
  [/^no aclara moneda; asumí (.+)$/i, "Currency not stated. $1 assumed"],
  [/^Los presupuestos sin moneda explícita se interpretaron en (.+)\.$/i, "Quotes without a currency were treated as $1."],
  [/^(.*) \(cotización que indicaste\)$/i, "$1 (exchange rate you provided)"],
  [/^(.*) \(open\.er-api\.com, tasa de referencia\)$/i, "$1 (reference rate from open.er-api.com)"],
  [/^Modo prueba: el mail va a (.+), no al proveedor\. El PDF te lo dejo acá\.$/i, "Test mode: the email goes to $1. The PDF will be available here."],
  [/^El mail va a (.+)\. El PDF te lo dejo acá\.$/i, "The email goes to $1. The PDF will be available here."],
  [/^(.+) no está autorizado para el mail\. Te dejo el PDF de la orden igual\.$/i, "$1 is not an approved recipient. You can download the order as a PDF."],
];

export function localizeResult(value: string, locale: Locale): string {
  if (locale === "es") return value;
  const key = value.trim().toLowerCase();
  if (Object.hasOwn(labels, key)) return labels[key];
  if (key.startsWith("falta ")) {
    return "Missing: " + value.slice(6).split(", ").map((field) => localizeResult(field, locale)).join(", ");
  }
  const pattern = patterns.find(([search]) => search.test(value));
  return pattern ? value.replace(...pattern) : value;
}

const statusCopy: Record<string, string> = {
  cancelled: "Purchase order canceled.",
  sent: "Purchase order emailed. You can download the PDF below.",
  delivered: "Your purchase order PDF is ready to download.",
  already_sent: "This purchase order was already processed.",
  nothing_pending: "There is no pending order. Compare your quotes again if the order expired.",
  comparison_unavailable: "This comparison is no longer current. Compare the quotes again to continue.",
  send_failed: "Could not send the purchase order. Please try again.",
  api_error: "Could not analyze the quote files. Check the files and try again.",
  needs_input: "The agent needs more information to compare these quotes. See the details below.",
  awaiting_confirmation: "The purchase order is still waiting for you to confirm or cancel.",
};

export function replyMessage(reply: Reply, locale: Locale) {
  return locale === "en" && Object.hasOwn(statusCopy, reply.status) ? statusCopy[reply.status] : clean(reply.text);
}


// Keep error details and delivery IDs available in the backend's original wording.
export function replyDetails(reply: Reply, locale: Locale) {
  return locale === "en" && Object.hasOwn(statusCopy, reply.status) ? clean(reply.text) : null;
}
