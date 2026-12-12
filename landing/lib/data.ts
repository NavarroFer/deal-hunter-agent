// Output of fetch-agent's own scoring (quotes.evaluate) for the bundled A4 example.
// Supplier names are fictitious. Re-run the agent before changing any figure.

export type Quote = {
  name: string;
  unit: number;
  iva: "incluido" | "no incluido";
  total: number;
  days: number;
  pay: string;
  parts: { precio: number; entrega: number; pago: number; datos: number };
  score: number;
  note?: string;
};

export const quotes: Quote[] = [
  { name: "OfiMax", unit: 5200, iva: "incluido", total: 1_040_000, days: 2, pay: "contado",
    parts: { precio: 47.1, entrega: 25, pago: 9, datos: 10 }, score: 91.1 },
  { name: "Papelera Sur", unit: 4500, iva: "no incluido", total: 1_089_000, days: 3, pay: "30 días",
    parts: { precio: 45, entrega: 18.8, pago: 12, datos: 10 }, score: 85.7 },
  { name: "Distribuidora Norte", unit: 4900, iva: "incluido", total: 980_000, days: 7, pay: "50% anticipo",
    parts: { precio: 50, entrega: 9.4, pago: 4.5, datos: 9 }, score: 72.9, note: "no dice hasta cuándo vale" },
];

export const weights = [
  { key: "precio", label: "Precio", max: 50, rule: "El total con IVA, en la misma moneda." },
  { key: "entrega", label: "Entrega", max: 25, rule: "Cuántos días tarda en llegar." },
  { key: "pago", label: "Pago", max: 15, rule: "Cuánto aire te da para pagar." },
  { key: "datos", label: "Datos completos", max: 10, rule: "Si el presupuesto dice todo lo que tiene que decir." },
] as const;

export const ars = (n: number) => `$${n.toLocaleString("es-AR")}`;
export const pts = (n: number) => n.toLocaleString("es-AR", { minimumFractionDigits: 1 });

export const repoUrl = "https://github.com/NavarroFer/deal-hunter-agent";
export const agentUrl = process.env.NEXT_PUBLIC_AGENT_URL ?? "";

export const themes = [
  { id: "panel", label: "Panel" },
  { id: "tabla", label: "Tabla" },
  { id: "talonario", label: "Talonario" },
  { id: "afiche", label: "Afiche" },
] as const;
