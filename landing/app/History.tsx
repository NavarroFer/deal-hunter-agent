"use client";

import { ArrowDown, ArrowUp } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { daysLabel, numberLocale, sitePaths, translator, type Locale } from "../lib/i18n";
import { matchKey } from "../lib/history";
import { accounts, signInWithGoogle, supabase, useEmail } from "../lib/supabase";
import { money } from "./probar/Results";

type Article = { clave: string; descripcion: string; cantidad: number | null; precio: number };
type Quote = {
  id: string;
  total: number;
  plazo_dias: number | null;
  pago: string | null;
  puntaje: number;
  partes: { completitud?: number };
  elegible: boolean;
  gano: boolean;
  articulos: Article[];
  proveedores: { clave: string; nombre: string };
};
type Comparison = { id: string; necesidad: string; moneda: string; creado: string; presupuestos: Quote[] };
type Entry = Quote & { comparison: Comparison };

// Two totals are comparable only when they are for the same purchase in the same currency.
function basket({ comparison, articulos }: Entry) {
  const goods = articulos.length
    ? articulos.map((a) => a.clave + "×" + a.cantidad).sort().join("|")
    : comparison.necesidad && matchKey(comparison.necesidad);
  return goods && comparison.moneda + " " + goods;
}

export function History({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const email = useEmail();
  const paths = sitePaths(locale);
  const [list, setList] = useState<Comparison[]>();
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    const db = await supabase();
    const { data, error } = await db
      .from("comparaciones")
      .select("id, necesidad, moneda, creado, presupuestos(id, total, plazo_dias, pago, puntaje, partes, elegible, gano, articulos, proveedores(clave, nombre))")
      .order("creado", { ascending: false })
      .limit(200);
    if (error) setError(t("No pude cargar tu historial.", "Could not load your history."));
    else setList(data as unknown as Comparison[]);
  }, [locale]);

  useEffect(() => {
    if (email) void load();
    else setList(undefined);
  }, [email, load]);

  async function remove(id: string) {
    if (!confirm(t("¿Borrar esta comparación del historial? No se puede deshacer.", "Delete this comparison from your history? This cannot be undone."))) return;
    const db = await supabase();
    const { error } = await db.from("comparaciones").delete().eq("id", id);
    if (error) setError(t("No pude borrarla. Probá de nuevo.", "Could not delete it. Try again."));
    else await load();
  }

  if (!accounts) return <p>{t("El historial no está disponible por ahora.", "History is not available right now.")}</p>;
  if (email === "") {
    return (
      <>
        <p>{t("Entrá con tu cuenta para ver los presupuestos que guardaste.", "Sign in to see the quotes you saved.")}</p>
        <button className="btn primary" type="button" onClick={() => signInWithGoogle(locale, paths.history)}>
          {t("Entrar con Google", "Sign in with Google")}
        </button>
      </>
    );
  }
  if (error && !list) {
    return (
      <>
        <p className="note bad" role="alert">{error}</p>
        <button className="btn secondary" type="button" onClick={() => load()}>{t("Reintentar", "Try again")}</button>
      </>
    );
  }
  if (!list) return <p role="status">{t("Cargando tu historial…", "Loading your history…")}</p>;
  if (!list.length) {
    return (
      <>
        <p>{t("Todavía no hay nada guardado. Compará presupuestos con tu sesión abierta y aparecen acá.",
          "Nothing saved yet. Compare quotes while signed in and they will show up here.")}</p>
        <Link className="btn primary" href={paths.try}>{t("Comparar presupuestos", "Compare quotes")}</Link>
      </>
    );
  }

  const day = (iso: string) => new Date(iso).toLocaleDateString(numberLocale(locale), { day: "2-digit", month: "2-digit", year: "2-digit" });
  const number = (n: number) => n.toLocaleString(numberLocale(locale), { maximumFractionDigits: 1 });

  // Newest first, so "the previous one" is the next entry.
  const suppliers = new Map<string, Entry[]>();
  for (const comparison of list) {
    for (const quote of comparison.presupuestos) {
      const key = quote.proveedores.clave;
      suppliers.set(key, [...(suppliers.get(key) ?? []), { ...quote, comparison }]);
    }
  }

  // Green when the change is good for the buyer, red when it is bad. The arrow and sign say it too.
  const change = (diff: number, label: string, lowerIsBetter: boolean) =>
    diff !== 0 && (
      <small className={(diff < 0) === lowerIsBetter ? "delta better" : "delta worse"}>
        {diff > 0 ? <ArrowUp aria-hidden="true" /> : <ArrowDown aria-hidden="true" />}
        {diff > 0 ? "+" : "−"}{label}
      </small>
    );
  const percent = (now: number, before: number, lowerIsBetter = true) =>
    before > 0 && change(Math.round((now / before - 1) * 1000) / 10, number(Math.abs(Math.round((now / before - 1) * 1000) / 10)) + " %", lowerIsBetter);

  return (
    <>
      {error && <p className="note bad" role="alert">{error}</p>}
      {[...suppliers.values()].map((entries) => {
        const name = entries[0].proveedores.nombre;
        const won = entries.filter((e) => e.gano).length;
        const articles = new Map<string, { name: string; prices: { price: number; currency: string; date: string }[] }>();
        for (const entry of entries) {
          for (const a of entry.articulos) {
            const article = articles.get(a.clave) ?? { name: a.descripcion, prices: [] };
            article.prices.push({ price: a.precio, currency: entry.comparison.moneda, date: entry.comparison.creado });
            articles.set(a.clave, article);
          }
        }
        return (
          <section key={entries[0].proveedores.clave} className="supplier">
            <h2>{name}</h2>
            <p className="hint">
              {entries.length === 1 ? t("1 presupuesto", "1 quote") : entries.length + t(" presupuestos", " quotes")}
              {" · "}{t("ganó ", "won ")}{won}
            </p>
            <div className="scroll history quotes" role="region" aria-label={name} tabIndex={0}>
              <table className="rank">
                <thead>
                  <tr>
                    <th scope="col">{t("Fecha", "Date")}</th>
                    <th scope="col">{t("Pedido", "Purchase")}</th>
                    <th scope="col" className="num">Total</th>
                    <th scope="col" className="num">{t("Entrega", "Delivery")}</th>
                    <th scope="col">{t("Pago", "Payment")}</th>
                    <th scope="col" className="num">{t("Datos", "Details")}</th>
                    <th scope="col" className="num">{t("Puntaje", "Score")}</th>
                  </tr>
                </thead>
                <tbody>
                  {entries.map((e, i) => {
                    const before = entries[i + 1];
                    const same = before && basket(e) && entries.slice(i + 1).find((other) => basket(other) === basket(e));
                    const complete = e.partes.completitud;
                    return (
                      <tr key={e.id}>
                        <td data-label={t("Fecha", "Date")}>{day(e.comparison.creado)}</td>
                        <td data-label={t("Pedido", "Purchase")}>{e.comparison.necesidad || "—"}<small>{e.gano ? t("Ganó", "Won") : e.elegible ? t("No ganó", "Did not win") : t("No elegible", "Not eligible")}</small></td>
                        <td className="num" data-label="Total">{money(e.total, e.comparison.moneda, locale)}{same && percent(e.total, same.total)}</td>
                        <td className="num" data-label={t("Entrega", "Delivery")}>
                          {e.plazo_dias === null ? "—" : daysLabel(e.plazo_dias, locale)}
                          {before && e.plazo_dias !== null && before.plazo_dias !== null && change(e.plazo_dias - before.plazo_dias, daysLabel(Math.abs(e.plazo_dias - before.plazo_dias), locale), true)}
                        </td>
                        <td data-label={t("Pago", "Payment")}>
                          {e.pago || "—"}
                          {before && (before.pago ?? "") !== (e.pago ?? "") && <small>{t("Antes: ", "Before: ")}{before.pago || "—"}</small>}
                        </td>
                        <td className="num" data-label={t("Datos", "Details")}>
                          {complete === undefined ? "—" : number(complete) + "/10"}
                          {before && complete !== undefined && before.partes.completitud !== undefined && change(complete - before.partes.completitud, number(Math.abs(complete - before.partes.completitud)), false)}
                        </td>
                        <td className="num" data-label={t("Puntaje", "Score")}>{number(e.puntaje)}{before && change(Math.round((e.puntaje - before.puntaje) * 10) / 10, number(Math.abs(e.puntaje - before.puntaje)), false)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {articles.size > 0 && (
              <details className="history prices">
                <summary>{t("Precio por artículo", "Unit prices")} ({articles.size})</summary>
                <table className="rank">
                  <thead>
                    <tr>
                      <th scope="col">{t("Artículo", "Item")}</th>
                      <th scope="col" className="num">{t("Último precio con IVA", "Latest price incl. VAT")}</th>
                      <th scope="col" className="num">{t("Anterior", "Previous")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...articles].map(([key, article]) => {
                      const [last] = article.prices;
                      const previous = article.prices.slice(1).find((p) => p.currency === last.currency);
                      return (
                        <tr key={key}>
                          <td>{article.name}</td>
                          <td className="num">{money(last.price, last.currency, locale)}{previous && percent(last.price, previous.price)}</td>
                          <td className="num">{previous ? <>{money(previous.price, previous.currency, locale)}<small>{day(previous.date)}</small></> : "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </details>
            )}
          </section>
        );
      })}

      <p className="hint">{t("El total se compara solo entre pedidos iguales. El puntaje es relativo a los otros presupuestos de cada vez.",
        "Totals are compared only across identical purchases. Scores are relative to the other quotes in each comparison.")}</p>

      <h2>{t("Comparaciones guardadas", "Saved comparisons")}</h2>
      <ul className="saved">
        {list.map((c) => (
          <li key={c.id}>
            <span>{day(c.creado)} · {c.necesidad || c.presupuestos.map((p) => p.proveedores.nombre).join(", ")}</span>
            <button className="btn secondary small" type="button" onClick={() => remove(c.id)}>{t("Borrar", "Delete")}</button>
          </li>
        ))}
      </ul>
    </>
  );
}
