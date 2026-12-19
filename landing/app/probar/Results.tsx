import { daysLabel, numberLocale, translator, type Locale } from "../../lib/i18n";
import { localizeResult, replyDetails, replyMessage } from "./resultCopy";
import { Check, Send } from "lucide-react";
import type { CSSProperties, ReactNode, Ref } from "react";
import { ars, pts, scoreWeights, type ScoreWeights } from "../../lib/data";
import { UnitPrices, type UnitPriceMatrix } from "./UnitPrices";

type Row = {
  supplier: string;
  total: number;
  delivery_days: number | null;
  payment: string | null;
  score: number;
  parts?: ScoreWeights;
  eligible: boolean;
  iva_included?: boolean | null;
  problems: string[];
};

export type Ranking = {
  need?: string;
  currency: string;
  notes: string[];
  winner: string;
  saving: number;
  rows: Row[];
  method?: string;
  unit_prices?: UnitPriceMatrix;
  delivery_note?: string;
  sendable?: boolean;
  weights?: ScoreWeights;
  comparison_id?: string;
  comparison_revision?: string;
  sample?: boolean;
};

export type Intake = {
  step: "need" | "source" | "quote" | "more";
  need: string;
  collected: number;
  suppliers: string[];
};

export type Reply = { text: string; status: string; data?: Ranking; pdf?: string; pdf_name?: string; intake?: Intake };

export const money = (n: number, currency: string, locale: Locale) =>
  currency === "ARS" ? ars(Math.round(n), locale) : currency + " " + n.toLocaleString(numberLocale(locale));

const order = (i: number) => ({ "--i": i }) as CSSProperties;

export function Results({
  locale,
  reply,
  data,
  busy,
  settled,
  answer,
  error,
  outcome,
  respond,
  rankingOptions,
}: {
  locale: Locale;
  reply: Reply;
  data: Ranking;
  busy: "" | "compare" | "answer" | "chat" | "rerank";
  settled: boolean;
  answer: Reply | null;
  error: string;
  outcome: Ref<HTMLDivElement>;
  respond: (word: "confirmo" | "cancelar") => void;
  rankingOptions?: ReactNode;
}) {
  const t = translator(locale);
  const weights = scoreWeights(locale, data.weights);
  const decided = reply.status !== "no_winner";
  const best = data.rows[0];
  const orderDetails = answer ? replyDetails(answer, locale) : null;
  const noVat = new Set(data.unit_prices?.suppliers.filter((s) => s.iva_included === false).map((s) => s.name));
  const risks = data.rows.filter((r) => r.problems.length);

  return (
    <>
      <div className="verdict-head">
        {reply.status === "demo" && <p className="demo-flag">{t("Simulación con cinco presupuestos.", "Simulation with five supplier quotes.")}</p>}
        <h2>
          {decided ? <>{t("Conviene", "Recommended:")} <span className="hook">{data.winner}</span></> : t("Ningún presupuesto se puede elegir", "No quotes are eligible")}
        </h2>
        {decided && (
          <div className="stats">
            <p><span>{t("Total con IVA", "Total incl. VAT")}</span><strong>{money(best.total, data.currency, locale)}</strong></p>
            {data.saving > 0 && (
              <p><span>{t("Frente al más caro", "Compared with the highest quote")}</span><strong>−{money(data.saving, data.currency, locale)}</strong></p>
            )}
            <p><span>{t("Entrega", "Delivery")}</span><strong>{best.delivery_days === null ? "?" : daysLabel(best.delivery_days, locale)}</strong></p>
            <p><span>{t("Puntos sobre 100", "Score out of 100")}</span><strong>{pts(best.score, locale)}</strong></p>
          </div>
        )}
      </div>

      {rankingOptions}

      <ol className="slips ranked" aria-label={t("Ranking de proveedores", "Supplier rankings")}>
        {data.rows.map((row, i) => {
          const wins = decided && i === 0 && row.eligible;
          return (
            <li
              key={`${row.supplier}-${i}`}
              className={`slip ${wins ? "winner" : row.eligible ? "" : "out"}`}
              style={order(i)}
            >
              <div className="supplier-heading">
                <h3>{row.supplier}</h3>
                {(row.iva_included === false || noVat.has(row.supplier)) && <span className="vat-note">{t("Cotizó sin IVA", "Quoted excluding VAT")}</span>}
              </div>
              <p className="total">
                {t("Total", "Total")} <span className="roll"><strong>{money(row.total, data.currency, locale)}</strong></span>
              </p>
              <p className="terms">{row.delivery_days === null ? t("Entrega sin aclarar", "Delivery not specified") : `${t("Llega en", "Arrives in")} ${daysLabel(row.delivery_days, locale)}`}. {t("Pago:", "Payment:")} {row.payment ? localizeResult(row.payment, locale) : t("sin aclarar", "not specified")}.</p>
              <p className="tags">
                <span className={`tag ${wins ? "good" : row.eligible ? "" : "bad"}`}>
                  {wins ? t("Conviene: ", "Recommended: ") : row.eligible ? `${t("Puesto", "Rank")} ${i + 1}: ` : t("No puede ganar: ", "Ineligible: ")}
                  {pts(row.score, locale)} pts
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
                          ? busy === "answer" ? t("Enviando…", "Sending…") : t("Confirmar y enviar por mail", "Confirm and email order")
                          : busy === "answer" ? t("Armando…", "Preparing…") : t("Descargar PDF de la orden", "Download purchase order PDF")}
                      </button>
                    )}
                    {answer?.status === "sent" && <p className="hint">{t("Orden enviada por mail.", "Order emailed.")}</p>}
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
            </li>
          );
        })}
      </ol>

      {data.rows.every((r) => r.parts) && (
        <div className="card score-card">
          <h3>{t("De dónde salen los puntos", "How the scores break down")}</h3>
          <ul className="stacks">
            {data.rows.map((row, i) => (
              <li key={`${row.supplier}-${i}`}>
                <span className="who">{row.supplier}<small>{money(row.total, data.currency, locale)}</small></span>
                <span
                  className="stack"
                  role="img"
                  aria-label={weights.map((w) => t(`${w.label}: ${pts(row.parts![w.apiKey], locale)} de ${w.max}`, `${w.label}: ${pts(row.parts![w.apiKey], locale)} out of ${w.max}`)).join(", ")}
                >
                  {weights.map((w) => (
                    <i key={w.key} className={w.key} style={{ "--p": `${row.parts![w.apiKey]}%` } as CSSProperties} />
                  ))}
                </span>
                <b>{pts(row.score, locale)}</b>
              </li>
            ))}
          </ul>
          <dl className="legend">
            {weights.map((w) => (
              <div key={w.key}>
                <dt><i className={w.key} aria-hidden="true" />{w.label} <span>{t("hasta", "up to")} {w.max}</span></dt>
                <dd>{w.rule}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {data.method?.startsWith("OpenAI · ") && <p className="hint">{t("Lectura:", "Processed with:")} {data.method}.</p>}

      {data.unit_prices && data.unit_prices.items.length > 0 && (
        <div className="card sheet">
          <UnitPrices locale={locale} matrix={data.unit_prices} currency={data.currency} demo={reply.status === "demo"} />
        </div>
      )}

      {(risks.length > 0 || data.notes.length > 0) && (
        <div className="card sheet">
          <h3>{t("Faltantes y riesgos", "Missing details and risks")}</h3>
          <ul className="risks">
            {risks.map((r, i) => (
              <li key={i}><strong>{r.supplier}</strong>: {r.problems.map((problem) => localizeResult(problem, locale)).join("; ")}.</li>
            ))}
            {data.notes.map((note) => <li key={note}>{localizeResult(note, locale)}</li>)}
          </ul>
        </div>
      )}

      {reply.status === "awaiting_confirmation" && (
        <div className="order stage">
          <div className="card order-card">
            <h3>{data.sendable ? t(`¿Confirmo la orden para ${data.winner}?`, `Send the purchase order to ${data.winner}?`) : t(`¿Armo la orden en PDF para ${data.winner}?`, `Prepare the purchase order PDF for ${data.winner}?`)}</h3>
            <p>{data.delivery_note && localizeResult(data.delivery_note, locale)}</p>
            {!data.sendable && (
              <p className="hint">{t("El mail solo sale a direcciones autorizadas. El PDF te queda igual.", "Email is limited to approved recipients. You can still download the PDF.")}</p>
            )}
            <div className="actions">
              <button
                className="btn primary"
                type="button"
                disabled={busy !== "" || settled}
                onClick={() => respond("confirmo")}
              >
                {data.sendable
                  ? busy === "answer" ? t("Enviando…", "Sending…") : t("Confirmar y enviar la orden", "Confirm and send order")
                  : busy === "answer" ? t("Armando…", "Preparing…") : t("Descargar PDF de la orden", "Download purchase order PDF")}
                <Send aria-hidden="true" />
              </button>
              <button
                className="btn secondary"
                type="button"
                disabled={busy !== "" || settled}
                onClick={() => respond("cancelar")}
              >
                {t("Cancelar", "Cancel")}
              </button>
            </div>
          </div>
        </div>
      )}
      {answer && (
        <div className="outcome chat card sheet" ref={outcome} tabIndex={-1}>
          <p className={`agent ${answer.status === "sent" || answer.status === "delivered" ? "sent" : answer.status === "send_failed" ? "bad" : ""}`}>
            <Check aria-hidden="true" />
            <span>{replyMessage(answer, locale)}</span>
          </p>
          {orderDetails && (
            <details className="hint"><summary>Original order details (Spanish)</summary><p>{orderDetails}</p></details>
          )}
          {answer.pdf && answer.pdf_name && (
            <div className="actions">
              <a className="btn primary" download={answer.pdf_name} href={`data:application/pdf;base64,${answer.pdf}`}>
                {t("Descargar", "Download")} {answer.pdf_name}
              </a>
            </div>
          )}
        </div>
      )}
      {error && <p className="note bad">{error}</p>}
    </>
  );
}
