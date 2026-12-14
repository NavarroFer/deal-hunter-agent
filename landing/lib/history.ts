import type { Ranking } from "../app/probar/Results";
import { supabase } from "./supabase";

// A comparison made before signing in waits here until the visitor comes back.
const PENDING = "dh_pendiente";

// The same supplier or article, however it was typed.
export const matchKey = (text: string) =>
  text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase()
    .replace(/[^\p{Letter}\p{Number}]+/gu, " ").trim().slice(0, 200) || "-";

export function toPayload(data: Ranking) {
  return {
    necesidad: (data.need ?? "").slice(0, 500),
    moneda: data.currency,
    presupuestos: data.rows.map((row, column) => ({
      clave: matchKey(row.supplier),
      nombre: row.supplier.slice(0, 200) || "-",
      total: row.total,
      plazo_dias: row.delivery_days,
      pago: row.payment?.slice(0, 500) ?? null,
      puntaje: row.score,
      partes: row.parts ?? {},
      elegible: row.eligible,
      gano: row.eligible && column === 0,
      problemas: row.problems,
      // Offers are in the same order as the ranked rows. Unit prices include VAT.
      articulos: (data.unit_prices?.items ?? []).slice(0, 60).flatMap((item) => {
        const offer = item.offers[column];
        return offer
          ? [{ clave: matchKey(item.description), descripcion: item.description.slice(0, 120), cantidad: offer.quantity ?? null, precio: offer.with_iva }]
          : [];
      }),
    })),
  };
}

export type Payload = ReturnType<typeof toPayload>;
export type Saved = "saved" | "already" | "error";

export async function save(payload: Payload): Promise<Saved> {
  try {
    const db = await supabase();
    const { data, error } = await db.rpc("guardar_comparacion", { datos: payload });
    return error ? "error" : data ? "saved" : "already";
  } catch {
    return "error";
  }
}

export const keepPending = (payload: Payload) => sessionStorage.setItem(PENDING, JSON.stringify(payload));
export const dropPending = () => sessionStorage.removeItem(PENDING);

export async function savePending(): Promise<Saved | null> {
  const waiting = sessionStorage.getItem(PENDING);
  if (!waiting) return null;
  dropPending();
  const result = await save(JSON.parse(waiting));
  if (result === "error") sessionStorage.setItem(PENDING, waiting);
  return result;
}
