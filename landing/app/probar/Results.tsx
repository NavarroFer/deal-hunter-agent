import { Check, Send } from "lucide-react";
import type { CSSProperties, Ref } from "react";
import { ars, pts, weights } from "../../lib/data";
import { UnitPrices, type UnitPriceMatrix } from "./UnitPrices";

type Row = {
  supplier: string;
  total: number;
  delivery_days: number | null;
  payment: string | null;
  score: number;
  parts?: { precio: number; plazo: number; pago: number; completitud: number };
  eligible: boolean;
  problems: string[];
};

type Ranking = {
  currency: string;
  notes: string[];
  winner: string;
  saving: number;
  rows: Row[];
  method?: string;
  unit_prices?: UnitPriceMatrix;
  delivery_note?: string;
  sendable?: boolean;
};

export type Reply = { text: string; status: string; data?: Ranking; pdf?: string; pdf_name?: string };

// The agent and the landing name two of the score's parts differently.
const PART = { precio: "precio", entrega: "plazo", pago: "pago", datos: "completitud" } as const;

// Strips only paired markdown, so masked addresses (f***@dominio) and file_names survive.
export const clean = (text: string) =>
  text
    .replace(/^### .*\n+/, "")
    .replace(/(?<!\*)\*\*(?![*\s])([^*\n]+?)(?<!\s)\*\*(?!\*)/g, "$1")
    .replace(/`([^`\n]+)`/g, "$1")
    .replace(/^_(.+)_$/gm, "$1");

export const money = (n: number, currency: string) =>
  currency === "ARS" ? ars(Math.round(n)) : `${currency} ${n.toLocaleString("es-AR")}`;

const delivery = (days: number | null) => (days === null ? "Entrega sin aclarar" : `Llega en ${days} días`);
const order = (i: number) => ({ "--i": i }) as CSSProperties;

export function Results({
  reply,
  data,
  busy,
  settled,
  answer,
  error,
  outcome,
  respond,
}: {
  reply: Reply;
  data: Ranking;
  busy: "" | "compare" | "answer";
  settled: boolean;
  answer: Reply | null;
  error: string;
  outcome: Ref<HTMLDivElement>;
  respond: (word: "confirmo" | "cancelar") => void;
}) {
  const decided = reply.status !== "no_winner";
  const best = data.rows[0];
  const noVat = new Set(data.unit_prices?.suppliers.filter((s) => s.iva_included === false).map((s) => s.name));
  const risks = data.rows.filter((r) => r.problems.length);

  return (
    <>
      <div className="verdict-head">
        {reply.status === "demo" && <p className="demo-flag">Simulación con cinco presupuestos.</p>}
        <h2>
          {decided ? <>Conviene <span className="hook">{data.winner}</span></> : "Ningún presupuesto se puede elegir"}
        </h2>
        {decided && (
          <div className="stats">
            <p><span>Total con IVA</span><strong>{money(best.total, data.currency)}</strong></p>
            {data.saving > 0 && (
              <p><span>Frente al más caro</span><strong>−{money(data.saving, data.currency)}</strong></p>
            )}
            <p><span>Entrega</span><strong>{best.delivery_days === null ? "?" : `${best.delivery_days} días`}</strong></p>
            <p><span>Puntos sobre 100</span><strong>{pts(best.score)}</strong></p>
          </div>
        )}
      </div>

      <ol className="slips ranked" aria-label="Ranking de proveedores">
        {data.rows.map((row, i) => {
          const wins = decided && i === 0 && row.eligible;
          return (
            <li
              key={`${row.supplier}-${i}`}
              className={`slip ${wins ? "winner" : row.eligible ? "" : "out"}`}
              style={order(i)}
            >
              <h3>{row.supplier}</h3>
              <p className="total">
                Total <span className="roll"><strong>{money(row.total, data.currency)}</strong></span>
              </p>
              <p className="terms">{delivery(row.delivery_days)}. Pago: {row.payment || "sin aclarar"}.</p>
              <p className="tags">
                <span className={`tag ${wins ? "good" : row.eligible ? "" : "bad"}`}>
                  {wins ? "Conviene: " : row.eligible ? `Puesto ${i + 1}: ` : "No puede ganar: "}
                  {pts(row.score)} pts
                </span>
              </p>
              <div className="slip-actions">
                {wins && reply.status === "awaiting_confirmation" && (
                  <>
                    {!settled && (
                      <button
                        className="btn primary small"
                        type="button"
                        disabled={busy !== ""}
                        onClick={() => respond("confirmo")}
                      >
                        {data.sendable
                          ? busy === "answer" ? "Enviando…" : "Confirmar y enviar por mail"
                          : busy === "answer" ? "Armando…" : "Descargar PDF de la orden"}
                      </button>
                    )}
                    {answer?.status === "sent" && <p className="hint">Orden enviada por mail.</p>}
                    {answer?.pdf && answer.pdf_name && (
                      <a
                        className="btn secondary small"
                        download={answer.pdf_name}
                        href={`data:application/pdf;base64,${answer.pdf}`}
                      >
                        Descargar PDF
                      </a>
                    )}
                  </>
                )}
              </div>
              {noVat.has(row.supplier) && <span className="stamp">Cotizó sin IVA</span>}
            </li>
          );
        })}
      </ol>

      {data.rows.every((r) => r.parts) && (
        <div className="card score-card">
          <h3>De dónde salen los puntos</h3>
          <ul className="stacks">
            {data.rows.map((row, i) => (
              <li key={`${row.supplier}-${i}`}>
                <span className="who">{row.supplier}<small>{money(row.total, data.currency)}</small></span>
                <span
                  className="stack"
                  role="img"
                  aria-label={weights.map((w) => `${w.label}: ${pts(row.parts![PART[w.key]])} de ${w.max}`).join(", ")}
                >
                  {weights.map((w) => (
                    <i key={w.key} className={w.key} style={{ "--p": `${row.parts![PART[w.key]]}%` } as CSSProperties} />
                  ))}
                </span>
                <b>{pts(row.score)}</b>
              </li>
            ))}
          </ul>
          <dl className="legend">
            {weights.map((w) => (
              <div key={w.key}>
                <dt><i className={w.key} aria-hidden="true" />{w.label} <span>hasta {w.max}</span></dt>
                <dd>{w.rule}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {data.method?.startsWith("OpenAI · ") && <p className="hint">Lectura: {data.method}.</p>}

      {data.unit_prices && data.unit_prices.items.length > 0 && (
        <div className="card sheet">
          <UnitPrices matrix={data.unit_prices} currency={data.currency} />
        </div>
      )}

      {(risks.length > 0 || data.notes.length > 0) && (
        <div className="card sheet">
          <h3>Faltantes y riesgos</h3>
          <ul className="risks">
            {risks.map((r, i) => (
              <li key={i}><strong>{r.supplier}</strong>: {r.problems.join("; ")}.</li>
            ))}
            {data.notes.map((note) => <li key={note}>{note}</li>)}
          </ul>
        </div>
      )}

      {reply.status === "awaiting_confirmation" && (
        <div className="order stage">
          <div className="card order-card">
            <h3>{data.sendable ? "¿Confirmo" : "¿Armo"} la orden {data.sendable ? "" : "en PDF "}para {data.winner}?</h3>
            <p>{data.delivery_note}</p>
            {!data.sendable && (
              <p className="hint">El mail solo sale a direcciones autorizadas. El PDF te queda igual.</p>
            )}
            <div className="actions">
              <button
                className="btn primary"
                type="button"
                disabled={busy !== "" || settled}
                onClick={() => respond("confirmo")}
              >
                {data.sendable
                  ? busy === "answer" ? "Enviando…" : "Confirmar y enviar la orden"
                  : busy === "answer" ? "Armando…" : "Descargar PDF de la orden"}
                <Send aria-hidden="true" />
              </button>
              <button
                className="btn secondary"
                type="button"
                disabled={busy !== "" || settled}
                onClick={() => respond("cancelar")}
              >
                Cancelar
              </button>
            </div>
          </div>
        </div>
      )}
      {answer && (
        <div className="outcome chat card sheet" ref={outcome} tabIndex={-1}>
          <p className={`agent ${answer.status === "sent" || answer.status === "delivered" ? "sent" : answer.status === "send_failed" ? "bad" : ""}`}>
            <Check aria-hidden="true" />
            <span>{clean(answer.text)}</span>
          </p>
          {answer.pdf && answer.pdf_name && (
            <div className="actions">
              <a className="btn primary" download={answer.pdf_name} href={`data:application/pdf;base64,${answer.pdf}`}>
                Descargar {answer.pdf_name}
              </a>
            </div>
          )}
        </div>
      )}
      {error && <p className="note bad">{error}</p>}
    </>
  );
}
