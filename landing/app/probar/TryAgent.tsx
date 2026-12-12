"use client";

import { type CSSProperties, type DragEvent, useEffect, useRef, useState } from "react";
import { ars, weights } from "../../lib/data";
import { attach, type Attachment, MAX_DATA, MAX_FILES, rejection } from "./files";
import { Upload } from "./Upload";
import { UnitPrices, type UnitPriceMatrix } from "./UnitPrices";

type Row = {
  supplier: string;
  total: number;
  delivery_days: number | null;
  payment: string | null;
  score: number;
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

type Reply = { text: string; status: string; data?: Ranking; pdf?: string; pdf_name?: string };

// Strips only paired markdown, so masked addresses (f***@dominio) and file_names survive.
const clean = (text: string) =>
  text
    .replace(/^### .*\n+/, "")
    .replace(/(?<!\*)\*\*(?![*\s])([^*\n]+?)(?<!\s)\*\*(?!\*)/g, "$1")
    .replace(/`([^`\n]+)`/g, "$1")
    .replace(/^_(.+)_$/gm, "$1");
const money = (n: number, currency: string) =>
  currency === "ARS" ? ars(Math.round(n)) : `${currency} ${n.toLocaleString("es-AR")}`;

type Mode = "standard" | "live" | "demo";
type ComparisonCurrency = "" | "ARS" | "USD";

async function ask(text: string, files: Attachment[] = [], mode: Mode = "standard", currency: ComparisonCurrency = ""): Promise<Reply> {
  const response = await fetch(
    mode === "live" ? "/api/agent?mode=live" : "/api/agent",
    mode === "demo" ? undefined : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, files, comparison_currency: currency || undefined }),
    },
  ).catch(() => {
    throw new Error("No pude conectarme. Revisá tu internet y probá de nuevo.");
  });
  const result = await response.json().catch(() => ({ error: "La respuesta llegó incompleta." }));
  if (!response.ok || result.error) throw new Error(result.error ?? "No pude completar el pedido.");
  return result;
}

export function TryAgent() {
  const [files, setFiles] = useState<File[]>([]);
  const [need, setNeed] = useState("");
  const [currency, setCurrency] = useState<ComparisonCurrency>("");
  const [rejected, setRejected] = useState("");
  const [over, setOver] = useState(false);
  const [reply, setReply] = useState<Reply | null>(null);
  const [answer, setAnswer] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "compare" | "answer">("");
  const result = useRef<HTMLElement>(null);
  const outcome = useRef<HTMLDivElement>(null);

  // The confirm buttons disable themselves; keep keyboard focus on what they produced.
  useEffect(() => {
    if (answer) outcome.current?.focus();
  }, [answer]);

  function add(added: File[]) {
    const problems = added.map(rejection).filter(Boolean);
    const next = [...files, ...added.filter((file) => !rejection(file))];
    if (next.length > MAX_FILES) problems.push(`Comparo hasta ${MAX_FILES} archivos a la vez.`);
    setFiles(next.slice(0, MAX_FILES));
    setRejected(problems.join(" "));
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    add([...event.dataTransfer.files]);
  }

  async function compare(mode: "live" | "demo") {
    setReply(null);
    setAnswer(null);
    const missingFiles = mode === "live" && files.length < 2;
    setError(missingFiles ? "Subí al menos dos presupuestos para compararlos." : "");
    if (missingFiles) return showResult();
    setBusy("compare");
    showResult();
    try {
      if (mode === "demo") {
        setReply(await ask("", [], mode));
        return;
      }
      const attached = await Promise.all(files.map(attach));
      if (attached.reduce((total, file) => total + file.data.length, 0) > MAX_DATA) {
        throw new Error("Los archivos pesan demasiado juntos (máximo 2,8 MB). Sacá alguno o comprimí el PDF.");
      }
      const wanted = need.trim().replace(/^necesito\s+/i, "");
      setReply(await ask(wanted ? `Necesito ${wanted}, comparame` : "", attached, mode, currency));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  // The result sits below the form; bring it into view once it has rendered. It also takes
  // focus, because the button that was pressed is disabled while the agent works.
  function showResult() {
    requestAnimationFrame(() => {
      result.current?.scrollIntoView({ block: "start" });
      result.current?.focus({ preventScroll: true });
    });
  }

  function clear() {
    setFiles([]);
    setNeed("");
    setCurrency("");
    setRejected("");
    setError("");
    setReply(null);
    setAnswer(null);
  }

  async function respond(word: "confirmo" | "cancelar") {
    setBusy("answer");
    setError("");
    try {
      setAnswer(await ask(word));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const data = reply?.data;
  const settled = answer !== null && answer.status !== "send_failed";
  const title = !data
    ? ""
    : reply?.status === "no_winner"
      ? "Ningún presupuesto se puede elegir"
      : `Conviene ${data.winner}: ${money(data.rows[0].total, data.currency)}`;
  const announcement = busy === "compare" ? "Comparando…" : error || title || (reply ? clean(reply.text) : "");

  return (
    <div className="try-grid">
      <form
        className={over ? "panel over" : "panel"}
        onSubmit={(event) => {
          event.preventDefault();
          void compare("live");
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={(e) => !e.currentTarget.contains(e.relatedTarget as Node) && setOver(false)}
        onDrop={drop}
        aria-busy={busy !== ""}
      >
        <Upload
          files={files}
          onAdd={add}
          onRemove={(index) => {
            setFiles(files.filter((_, i) => i !== index));
            setRejected("");
          }}
        />
        {rejected && <p className="note bad" role="alert">{rejected}</p>}

        <label className="need">
          Qué necesitás comprar (opcional)
          <input
            value={need}
            maxLength={120}
            placeholder="200 resmas A4"
            aria-describedby="need-hint"
            onChange={(e) => setNeed(e.target.value)}
          />
        </label>
        <p className="hint" id="need-hint">Si indicás una cantidad, el agente la tiene en cuenta al comparar.</p>

        <label className="comparison-currency">
          Moneda de comparación
          <select
            value={currency}
            disabled={busy !== ""}
            aria-describedby="currency-hint"
            onChange={(e) => {
              const value = e.target.value;
              setCurrency(value === "ARS" || value === "USD" ? value : "");
            }}
          >
            <option value="">Automática (según los presupuestos)</option>
            <option value="ARS">Pesos argentinos (ARS)</option>
            <option value="USD">Dólares estadounidenses (USD)</option>
          </select>
        </label>
        <p className="hint" id="currency-hint">
          Para convertir, usamos la tasa de referencia de <a href="https://www.exchangerate-api.com">ExchangeRate-API</a>.
        </p>

        <div className="actions">
          <button className="btn primary" type="submit" disabled={busy !== ""}>
            {busy === "compare" ? "Comparando…" : "Comparar presupuestos"}
          </button>
          <button className="btn secondary" type="button" disabled={busy !== ""} onClick={() => compare("demo")}>
            Ver demo con 5 presupuestos
          </button>
          <button className="btn secondary" type="button" disabled={busy !== ""} onClick={clear}>Vaciar</button>
          <p className="hint">Lo que subas se envía al agente para compararlo.</p>
        </div>
      </form>

      <p className="sr-only" role="status">{announcement}</p>
      <section
        className="panel result"
        ref={result}
        tabIndex={-1}
        aria-label="Resultado de la comparación"
        aria-busy={busy === "compare"}
      >
        {busy === "compare" ? (
          <>
            <h2>Comparando…</h2>
            <p className="hint">Los archivos pueden tardar unos segundos en leerse.</p>
            <div className="scanning" aria-hidden="true"><i /><i /><i /></div>
          </>
        ) : !reply ? (
          <>
            <h2>{error ? "No salió la comparación" : "Acá aparece quién conviene"}</h2>
            <p className={error ? "note bad" : "hint"}>
              {error || "Subí los presupuestos y tocá «Comparar presupuestos»."}
            </p>
          </>
        ) : !data ? (
          <p className={reply.status === "api_error" ? "note bad" : "note"}>{clean(reply.text)}</p>
        ) : (
          <>
            {reply.status === "demo" && <p className="note">Simulación con cinco presupuestos.</p>}
            <h2>{title}</h2>
            {reply.status !== "no_winner" && data.saving > 0 && (
              <p>Ahorrás {money(data.saving, data.currency)} frente al más caro.</p>
            )}
            <div className="scroll">
              <table className="rank" aria-label="Ranking de proveedores">
                <thead>
                  <tr>
                    <th scope="col">Proveedor</th>
                    <th scope="col" className="num">Total con IVA</th>
                    <th scope="col" className="num extra">Entrega</th>
                    <th scope="col" className="extra">Pago</th>
                    <th scope="col" className="num">Puntos</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows.map((row, i) => (
                    <tr
                      key={`${row.supplier}-${i}`}
                      className={!row.eligible ? "out" : i === 0 ? "win" : ""}
                      style={{ "--i": i } as CSSProperties}
                    >
                      <td>
                        {row.supplier}
                        <small>
                          {row.delivery_days === null ? "entrega ?" : `${row.delivery_days} días`} · {row.payment || "pago ?"}
                        </small>
                      </td>
                      <td className="num">{money(row.total, data.currency)}</td>
                      <td className="num extra">{row.delivery_days === null ? "?" : `${row.delivery_days} días`}</td>
                      <td className="extra">{row.payment || "?"}</td>
                      <td className="num points">
                        {row.score.toLocaleString("es-AR", { minimumFractionDigits: 1 })}
                        <span className="meter" style={{ width: `${row.score}%` }} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="hint">
              Puntaje sobre 100: {weights.map((w) => `${w.label.toLowerCase()} ${w.max}`).join(", ")}.
              {data.method?.startsWith("OpenAI · ") && ` Lectura: ${data.method}.`}
            </p>

            {data.unit_prices && <UnitPrices matrix={data.unit_prices} currency={data.currency} />}

            {(data.rows.some((r) => r.problems.length) || data.notes.length > 0) && (
              <>
                <h3>Faltantes y riesgos</h3>
                <ul>
                  {data.rows.filter((r) => r.problems.length).map((r, i) => (
                    <li key={i}>{r.supplier}: {r.problems.join("; ")}.</li>
                  ))}
                  {data.notes.map((note) => <li key={note}>{note}</li>)}
                </ul>
              </>
            )}

            {reply.status === "awaiting_confirmation" && (
              <>
                <h3>{data.sendable ? "¿Confirmo" : "¿Armo"} la orden {data.sendable ? "" : "en PDF "}para {data.winner}?</h3>
                <p>{data.delivery_note}</p>
                {!data.sendable && (
                  <p className="hint">
                    El mail solo sale a direcciones autorizadas. El PDF te queda igual.
                  </p>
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
                      : busy === "answer" ? "Armando…" : "Quiero el PDF de la orden"}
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
              </>
            )}
            {answer && (
              <div className="outcome" ref={outcome} tabIndex={-1}>
                <p className={`note ${answer.status === "sent" || answer.status === "delivered" ? "sent" : answer.status === "send_failed" ? "bad" : ""}`}>
                  {clean(answer.text)}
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
        )}
      </section>
    </div>
  );
}
