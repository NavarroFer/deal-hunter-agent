"use client";

import { type DragEvent, useEffect, useRef, useState } from "react";
import { attach, type Attachment, MAX_DATA, MAX_FILES, rejection } from "./files";
import { clean, money, type Reply, Results } from "./Results";
import { Upload } from "./Upload";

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

const Ghosts = ({ reading = false }: { reading?: boolean }) => (
  <ul className={reading ? "ghosts reading" : "ghosts"} aria-hidden="true">
    {[0, 1, 2].map((n) => <li key={n}><i /><i /><i /></li>)}
  </ul>
);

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
      const next = await ask(word);
      setAnswer(next);
      if (next.status === "delivered" && next.pdf && next.pdf_name) {
        const link = document.createElement("a");
        link.href = `data:application/pdf;base64,${next.pdf}`;
        link.download = next.pdf_name;
        link.click();
      }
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
      <div className="stage">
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
      </div>

      <p className="sr-only" role="status">{announcement}</p>
      <section
        className="result"
        ref={result}
        tabIndex={-1}
        aria-label="Resultado de la comparación"
        aria-busy={busy === "compare"}
      >
        {busy === "compare" ? (
          <>
            <h2>Comparando…</h2>
            <p className="hint">Los archivos pueden tardar unos segundos en leerse.</p>
            <Ghosts reading />
          </>
        ) : !reply ? (
          <>
            <h2>{error ? "No salió la comparación" : "Acá aparece quién conviene"}</h2>
            <p className={error ? "note bad" : "hint"}>
              {error || "Subí los presupuestos y tocá «Comparar presupuestos»."}
            </p>
            <Ghosts />
          </>
        ) : !data ? (
          <p className={reply.status === "api_error" ? "note bad" : "note"}>{clean(reply.text)}</p>
        ) : (
          <Results
            reply={reply}
            data={data}
            busy={busy}
            settled={settled}
            answer={answer}
            error={error}
            outcome={outcome}
            respond={respond}
          />
        )}
      </section>
    </div>
  );
}
