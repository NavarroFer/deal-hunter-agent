import { numberLocale, type Locale } from "./i18n";

// Output of fetch-agent's own scoring (quotes.evaluate) for the bundled A4 example.
// Supplier names are fictitious. Re-run the agent before changing any figure.

export const quantity = 200;

export type Quote = {
  name: string;
  unit: number;
  iva: "incluido" | "no incluido";
  total: number;
  days: number;
  pay: string;
  parts: { precio: number; entrega: number; pago: number; datos: number };
  score: number;
};

export const quotes: Quote[] = [
  { name: "OfiMax", unit: 5200, iva: "incluido", total: 1_040_000, days: 2, pay: "contado",
    parts: { precio: 47.1, entrega: 25, pago: 9, datos: 10 }, score: 91.1 },
  { name: "Papelera Sur", unit: 4500, iva: "no incluido", total: 1_089_000, days: 3, pay: "30 días",
    parts: { precio: 45, entrega: 18.8, pago: 12, datos: 10 }, score: 85.7 },
  { name: "Distribuidora Norte", unit: 4900, iva: "incluido", total: 980_000, days: 7, pay: "50% anticipo",
    parts: { precio: 50, entrega: 9.4, pago: 4.5, datos: 9 }, score: 72.9 },
];

const criteria = [
  { key: "precio", apiKey: "precio", label: "Precio", rule: "El total con IVA, en la misma moneda." },
  { key: "entrega", apiKey: "plazo", label: "Entrega", rule: "Cuántos días tarda en llegar." },
  { key: "pago", apiKey: "pago", label: "Pago", rule: "Cuánto aire te da para pagar." },
  { key: "datos", apiKey: "completitud", label: "Datos completos", rule: "Si el presupuesto dice todo lo que tiene que decir." },
] as const;

export type ScoreWeights = Record<typeof criteria[number]["apiKey"], number>;
export const priorityPresets = {
  balanced: { precio: 50, plazo: 25, pago: 15, completitud: 10 },
  price: { precio: 100, plazo: 0, pago: 0, completitud: 0 },
  delivery: { precio: 0, plazo: 100, pago: 0, completitud: 0 },
} satisfies Record<string, ScoreWeights>;
export type Priority = keyof typeof priorityPresets | "custom";
export type Preference = keyof typeof priorityPresets | ScoreWeights;

const englishWeights = [
  { label: "Price", rule: "Total including VAT, in the same currency." },
  { label: "Delivery", rule: "How soon the order will arrive." },
  { label: "Payment", rule: "How much time you have to pay." },
  { label: "Completeness", rule: "Whether the quote includes the information needed to decide." },
];

export const weights = criteria.map((criterion) => ({ ...criterion, max: priorityPresets.balanced[criterion.apiKey] }));

export const scoreWeights = (locale: Locale, active: ScoreWeights = priorityPresets.balanced) =>
  criteria.map((criterion, index) => ({
    ...criterion, ...(locale === "en" ? englishWeights[index] : {}), max: active[criterion.apiKey],
  }));

export function toPreference(priority: Priority, custom: ScoreWeights): Preference | null {
  if (priority !== "custom") return priority;
  const parts = criteria.map(({ apiKey }) => ({ key: apiKey, share: custom[apiKey] * 100 }));
  const total = parts.reduce((sum, part) => sum + part.share, 0) / 100;
  if (!total) return null;
  const result = { precio: 0, plazo: 0, pago: 0, completitud: 0 };
  let remaining = 100;
  for (const { key, share } of parts) {
    result[key] = Math.floor(share / total);
    remaining -= result[key];
  }
  parts.sort((a, b) => (b.share % total) - (a.share % total));
  for (const { key } of parts.slice(0, remaining)) result[key] += 1;
  return result;
}

export const ars = (n: number, locale: Locale = "es") =>
  (locale === "en" ? "ARS " : "$") + n.toLocaleString(numberLocale(locale));
export const pts = (n: number, locale: Locale = "es") =>
  n.toLocaleString(numberLocale(locale), { minimumFractionDigits: 1 });

export const examplePrompt =
  "Necesito 200 resmas A4, comparame: Proveedor: Papelera Sur; Ítem: Resma A4 75g | 200 | $4.500; IVA: no incluido; Entrega: 3 días; Pago: 30 días; Validez: 31/01/2027; Email: ventas@papelerasur.example || Proveedor: OfiMax; Ítem: Resma A4 75g | 200 | $5.200; IVA: incluido; Entrega: 2 días; Pago: contado; Validez: 31/01/2027; Email: ventas@ofimax.example || Proveedor: Distribuidora Norte; Ítem: Resma A4 75g | 200 | $4.900; IVA: incluido; Entrega: 7 días; Pago: 50% anticipo; Email: ventas@norte.example";

export const repoUrl = "https://github.com/NavarroFer/deal-hunter-agent";
export const agentUrl =
  process.env.NEXT_PUBLIC_AGENT_URL || "https://asi1.ai/ai/deal-hunter-mdp";
export const agentProfileUrl =
  "https://agentverse.ai/agents/details/agent1qduwkeg4zpedpqne5wjppl25cuh7sxlp6uy7k7k3jwvwxgq2pp9kczafyrs/profile";
