"use client";

import { type CSSProperties, type DragEvent, type FormEvent, useRef, useState } from "react";
import { ars, weights } from "../../lib/data";
import { attach, type Attachment, exampleFiles, MAX_DATA, MAX_FILES, rejection } from "./files";
import { Upload } from "./Upload";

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

export function TryAgent() {
  const [files, setFiles] = useState<File[]>([]);
  const [need, setNeed] = useState("");
  const [text, setText] = useState("");
  const [rejected, setRejected] = useState("");
  const [over, setOver] = useState(false);
  const [reply, setReply] = useState<Reply | null>(null);
  const [answer, setAnswer] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "compare" | "answer">("");
  const [simulated, setSimulated] = useState(false);
  const result = useRef<HTMLElement>(null);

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

  async function loadExample() {
    try {
      setFiles(await exampleFiles());
      setNeed("200 resmas A4");
      setRejected("");
    } catch (e) {
      setRejected((e as Error).message);
    }
  }

  async function compare(event: FormEvent) {
    event.preventDefault();
    setReply(null);
    setAnswer(null);
    setSimulated(false);
    const empty = !files.length && !text.trim();
    setError(empty ? "Subí los presupuestos para compararlos." : "");
    if (empty) return showResult();
    setBusy("compare");
    showResult();
    try {
      const attached = await Promise.all(files.map(attach));
      if (attached.reduce((total, file) => total + file.data.length, 0) > MAX_DATA) {
        throw new Error("Los archivos pesan demasiado juntos (máximo 2,8 MB). Sacá alguno o comprimí el PDF.");
      }
      const wanted = need.trim().replace(/^necesito\s+/i, "");
      setReply(await ask([wanted && `Necesito ${wanted}, comparame`, text.trim()].filter(Boolean).join("\n\n"), attached));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  // The result sits below the form; bring it into view once it has rendered.
  function showResult() {
    requestAnimationFrame(() => result.current?.scrollIntoView({ block: "start" }));
  }

  function clear() {
    setFiles([]);
    setNeed("");
    setText("");
    setRejected("");
    setError("");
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
      <form
        className={over ? "panel over" : "panel"}
        onSubmit={compare}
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
          onExample={loadExample}
        />
        {rejected && <p className="note bad" role="alert">{rejected}</p>}

        <label className="need">
          Qué necesitás comprar (opcional)
          <input value={need} maxLength={120} placeholder="200 resmas A4" onChange={(e) => setNeed(e.target.value)} />
        </label>

        <details className="paste">
          <summary>Prefiero pegar el texto</summary>
          <label htmlFor="quotes">De 2 a 5 presupuestos</label>
          <textarea id="quotes" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
        </details>

        <div className="actions">
          <button className="btn primary" type="submit" disabled={busy !== ""}>
            {busy === "compare" ? "Comparando…" : "Comparar presupuestos"}
          </button>
          <button className="btn secondary" type="button" onClick={clear}>Vaciar</button>
          <p className="hint">Lo que subas se envía al agente para compararlo.</p>
        </div>
      </form>

      <section className="panel result" ref={result} aria-live="polite" aria-busy={busy === "compare"}>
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
