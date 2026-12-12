"use client";

import { type CSSProperties, type FormEvent, useRef, useState } from "react";
import { ars, weights } from "../../lib/data";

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
  delivery_note?: string;
  sendable?: boolean;
};

type Reply = { text: string; status: string; data?: Ranking };
type Attachment = { name: string; mime: string; data: string };

const example = `Necesito 200 resmas A4, comparame estas 3 cotizaciones

Proveedor: Papelera Sur
Ítem: Resma A4 75g | 200 | $4.500
IVA: no incluido
Entrega: 3 días
Pago: 30 días
Validez: 31/01/2027
Email: ventas@papelerasur.example

Proveedor: OfiMax
Ítem: Resma A4 75g | 200 | $5.200
IVA: incluido
Entrega: 2 días
Pago: contado
Validez: 31/01/2027
Email: ventas@ofimax.example

Proveedor: Distribuidora Norte
Ítem: Resma A4 75g | 200 | $4.900
IVA: incluido
Entrega: 7 días
Pago: 50% anticipo
Email: ventas@norte.example`;

const clean = (text: string) => text.replace(/^### .*\n+/, "").replace(/[`*_]{1,2}(?=\S)|(?<=\S)[`*_]{1,2}/g, "");
const money = (n: number, currency: string) =>
  currency === "ARS" ? ars(Math.round(n)) : `${currency} ${n.toLocaleString("es-AR")}`;

async function ask(text: string, files: Attachment[] = []): Promise<Reply> {
  const response = await fetch("/api/agent", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, files }),
  });
  const result = await response.json().catch(() => ({ error: "La respuesta llegó incompleta." }));
  if (!response.ok || result.error) throw new Error(result.error ?? "No pude completar el pedido.");
  return result;
}

function read(file: File): Promise<Attachment> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    const byName = { pdf: "application/pdf", csv: "text/csv" }[file.name.split(".").pop()!.toLowerCase()];
    reader.onload = () =>
      resolve({ name: file.name, mime: byName || "text/plain", data: String(reader.result).split(",")[1] });
    reader.onerror = () => reject(new Error(`No pude leer ${file.name}.`));
    reader.readAsDataURL(file);
  });
}

export function TryAgent() {
  const [text, setText] = useState(example);
  const [reply, setReply] = useState<Reply | null>(null);
  const [answer, setAnswer] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "compare" | "answer">("");
  const [names, setNames] = useState("");
  const [simulated, setSimulated] = useState(false);
  const files = useRef<HTMLInputElement>(null);
  const result = useRef<HTMLElement>(null);

  async function compare(event: FormEvent) {
    event.preventDefault();
    setBusy("compare");
    setReply(null);
    setAnswer(null);
    setSimulated(false);
    setError("");
    // On a phone the result sits below the form, off screen.
    if (window.matchMedia("(max-width: 62rem)").matches) result.current?.scrollIntoView();
    try {
      const attached = await Promise.all([...(files.current?.files ?? [])].slice(0, 5).map(read));
      setReply(await ask(text, attached));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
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

  return (
    <div className="try-grid">
      <form className="panel" onSubmit={compare} aria-busy={busy !== ""}>
        <label htmlFor="quotes">Tu compra y de 2 a 5 presupuestos</label>
        <textarea id="quotes" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="attach">
          <input
            id="files"
            className="sr-only"
            ref={files}
            type="file"
            multiple
            accept=".txt,.csv,.md,.pdf"
            onChange={(e) => setNames([...(e.target.files ?? [])].map((f) => f.name).join(", "))}
          />
          <label htmlFor="files" className="btn secondary small">Adjuntar archivos</label>
          <span className="hint">{names || "Texto, CSV o PDF"}</span>
        </div>
        <p className="hint">Lo que pegues se envía al agente para compararlo.</p>
        <div className="actions">
          <button className="btn primary" type="submit" disabled={busy !== ""}>
            {busy === "compare" ? "Comparando…" : "Comparar presupuestos"}
          </button>
          <button
            className="btn secondary"
            type="button"
            onClick={() => {
              setText("");
              if (files.current) files.current.value = "";
              setNames("");
              document.getElementById("quotes")?.focus();
            }}
          >
            Vaciar
          </button>
        </div>
      </form>

      <section className="panel result" ref={result} aria-live="polite" aria-busy={busy === "compare"}>
        {busy === "compare" ? (
          <>
            <h2>Comparando…</h2>
            <div className="scanning" aria-hidden="true"><i /><i /><i /></div>
          </>
        ) : !reply ? (
          <>
            <h2>{error ? "No salió la comparación" : "Todavía no hay comparación"}</h2>
            <p className={error ? "note bad" : "hint"}>
              {error || "Dejé tres presupuestos de ejemplo cargados. Tocá «Comparar presupuestos»."}
            </p>
          </>
        ) : !data ? (
          <p className="note">{clean(reply.text)}</p>
        ) : (
          <>
            <h2>
              {reply.status === "no_winner"
                ? "Ningún presupuesto se puede elegir"
                : `Conviene ${data.winner}: ${money(data.rows[0].total, data.currency)}`}
            </h2>
            {reply.status !== "no_winner" && (
              <p>Ahorrás {money(data.saving, data.currency)} frente al más caro.</p>
            )}
            <div className="scroll">
              <table className="rank">
                <thead>
                  <tr>
                    <th>Proveedor</th>
                    <th className="num">Total con IVA</th>
                    <th className="num extra">Entrega</th>
                    <th className="extra">Pago</th>
                    <th className="num">Puntos</th>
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
            </p>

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
                <h3>¿Envío la orden de compra a {data.winner}?</h3>
                <p>{data.delivery_note}</p>
                {!data.sendable && (
                  <p className="hint">
                    Por seguridad, esta versión pública solo envía a direcciones que autorizó quien administra el agente.
                  </p>
                )}
                <div className="actions">
                  {data.sendable ? (
                    <button
                      className="btn primary"
                      type="button"
                      disabled={busy !== "" || settled}
                      onClick={() => respond("confirmo")}
                    >
                      {busy === "answer" ? "Enviando…" : "Enviar la orden por mail"}
                    </button>
                  ) : (
                    <button className="btn primary" type="button" disabled={simulated || settled} onClick={() => setSimulated(true)}>
                      Simular el envío
                    </button>
                  )}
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
            {simulated && !settled && (
              <p className="note sent">
                Simulación: no se envió nada. Con un destinatario autorizado, acá sale el mail a {data.winner} y ves el ID de envío.
              </p>
            )}
            {answer && <p className={`note ${answer.status === "sent" ? "sent" : ""}`}>{clean(answer.text)}</p>}
            {error && <p className="note bad">{error}</p>}
          </>
        )}
      </section>
    </div>
  );
}
