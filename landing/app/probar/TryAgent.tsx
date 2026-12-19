"use client";

import { translator, type Locale } from "../../lib/i18n";
import { type DragEvent, useEffect, useRef, useState } from "react";
import { attach, type Attachment, MAX_DATA, MAX_FILES, rejection } from "./files";
import { replyDetails, replyMessage } from "./resultCopy";
import { money, type Ranking, type Reply, Results } from "./Results";
import { SaveStatus } from "./SaveStatus";
import { Upload } from "./Upload";
import { priorityPresets, toPreference, type Preference, type Priority, type ScoreWeights } from "../../lib/data";
import { PriorityPicker } from "./PriorityPicker";

type ComparisonCurrency = "" | "ARS" | "USD";

async function ask(locale: Locale, {
  mode = "standard", text = "", files = [], currency, preference, revision, comparisonId,
}: {
  mode?: "standard" | "live" | "demo" | "rerank";
  text?: string;
  files?: Attachment[];
  currency?: ComparisonCurrency;
  preference?: Preference;
  revision?: string;
  comparisonId?: string;
}): Promise<Reply> {
  const t = translator(locale);
  const query = new URLSearchParams({ lang: locale });
  if (mode === "live" || mode === "rerank") query.set("mode", "live");
  if (mode === "demo" && preference) query.set("preference", JSON.stringify(preference));
  const response = await fetch(`/api/agent?${query}`,
    mode === "demo" ? undefined : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text, files, comparison_currency: currency || undefined, preference,
        comparison_revision: revision, comparison_id: comparisonId, action: mode === "rerank" ? "rerank" : undefined,
      }),
    },
  ).catch(() => {
    throw new Error(t("No pude conectarme. Revisá tu internet y probá de nuevo.", "Could not connect. Check your internet connection and try again."));
  });
  const result = await response.json().catch(() => ({ error: t("La respuesta llegó incompleta.", "The response was incomplete. Please try again.") }));
  if (!response.ok || result.error) throw new Error(result.error ?? t("No pude completar el pedido.", "Could not complete the request."));
  return result;
}

const Ghosts = ({ reading = false }: { reading?: boolean }) => (
  <ul className={reading ? "ghosts reading" : "ghosts"} aria-hidden="true">
    {[0, 1, 2].map((n) => <li key={n}><i /><i /><i /></li>)}
  </ul>
);

export function TryAgent({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const [files, setFiles] = useState<File[]>([]);
  const [need, setNeed] = useState("");
  const [currency, setCurrency] = useState<ComparisonCurrency>("");
  const [priority, setPriority] = useState<Priority>("balanced");
  const [custom, setCustom] = useState<ScoreWeights>(priorityPresets.balanced);
  const [rejected, setRejected] = useState("");
  const [over, setOver] = useState(false);
  const [reply, setReply] = useState<Reply | null>(null);
  const [savedComparison, setSavedComparison] = useState<Ranking | null>(null);
  const [answer, setAnswer] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "compare" | "answer" | "rerank">("");
  const result = useRef<HTMLElement>(null);
  const outcome = useRef<HTMLDivElement>(null);
  const preference = toPreference(priority, custom);
  const picker = { locale, priority, custom, disabled: busy !== "", onPriority: setPriority, onCustom: setCustom };

  // The confirm buttons disable themselves; keep keyboard focus on what they produced.
  useEffect(() => {
    if (answer) outcome.current?.focus();
  }, [answer]);

  function add(added: File[]) {
    const problems = added.map((file) => rejection(file, locale)).filter(Boolean);
    const next = [...files, ...added.filter((file) => !rejection(file, locale))];
    if (next.length > MAX_FILES) problems.push(t(`Comparo hasta ${MAX_FILES} archivos a la vez.`, `You can compare up to ${MAX_FILES} files at once.`));
    setFiles(next.slice(0, MAX_FILES));
    setRejected(problems.join(" "));
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    add([...event.dataTransfer.files]);
  }

  async function compare(mode: "live" | "demo") {
    if (!preference) return;
    setReply(null);
    setSavedComparison(null);
    setAnswer(null);
    const missingFiles = mode === "live" && files.length < 2;
    setError(missingFiles ? t("Subí al menos dos presupuestos para compararlos.", "Upload at least two supplier quotes to compare.") : "");
    if (missingFiles) return showResult();
    setBusy("compare");
    showResult();
    try {
      if (mode === "demo") {
        setReply(await ask(locale, { mode, preference }));
        return;
      }
      const attached = await Promise.all(files.map((file) => attach(file, locale)));
      if (attached.reduce((total, file) => total + file.data.length, 0) > MAX_DATA) {
        throw new Error(t("Los archivos pesan demasiado juntos (máximo 2,8 MB). Sacá alguno o comprimí el PDF.", "The files exceed the 2.8 MB combined limit. Remove a file or compress a PDF."));
      }
      const wanted = need.trim().replace(/^(?:necesito|i need)\s+/i, "");
      const next = await ask(locale, {
        mode, text: wanted ? `Necesito ${wanted}, comparame` : "", files: attached, currency, preference,
      });
      setReply(next);
      setSavedComparison(next.data ?? null);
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
    setPriority("balanced");
    setCustom(priorityPresets.balanced);
    setRejected("");
    setError("");
    setReply(null);
    setSavedComparison(null);
    setAnswer(null);
  }

  async function respond(word: "confirmo" | "cancelar") {
    setBusy("answer");
    setError("");
    try {
      const next = await ask(locale, { text: word, revision: reply?.data?.comparison_revision });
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

  async function changeRanking() {
    if (!reply || !preference || busy || answer) return;
    setBusy("rerank");
    setError("");
    try {
      const next = await ask(locale, {
        mode: reply.status === "demo" ? "demo" : "rerank", preference,
        comparisonId: reply.data?.comparison_id,
      });
      if (!next.data) {
        setError(replyMessage(next, locale));
        return;
      }
      setReply(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  const data = reply?.data;
  const agentDetails = reply ? replyDetails(reply, locale) : null;
  const settled = answer !== null && answer.status !== "send_failed";
  const title = !data
    ? ""
    : reply?.status === "no_winner"
      ? t("Ningún presupuesto se puede elegir", "No quotes are eligible")
      : `${t("Conviene", "Recommended")} ${data.winner}: ${money(data.rows[0].total, data.currency, locale)}`;
  const requestedWeights = typeof preference === "string" ? priorityPresets[preference] : preference;
  const canReorder = !answer && (reply?.status === "demo" || !!data?.comparison_id);
  const rankingChanged = requestedWeights && (Object.keys(requestedWeights) as (keyof ScoreWeights)[]).some(
    (key) => requestedWeights[key] !== data?.weights?.[key],
  );
  const announcement = busy === "compare" ? t("Comparando…", "Comparing…")
    : busy === "rerank" ? t("Reordenando…", "Updating ranking…") : error || title || (reply ? replyMessage(reply, locale) : "");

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
            locale={locale}
            files={files}
            onAdd={add}
            onRemove={(index) => {
              setFiles(files.filter((_, i) => i !== index));
              setRejected("");
            }}
          />
          {rejected && <p className="note bad" role="alert">{rejected}</p>}

          <label className="need">
            {t("Qué necesitás comprar (opcional)", "What do you need to buy? (optional)")}
            <input
              value={need}
              maxLength={120}
              placeholder={t("200 resmas A4", "200 reams of A4 paper")}
              aria-describedby="need-hint"
              onChange={(e) => setNeed(e.target.value)}
            />
          </label>
          <p className="hint" id="need-hint">{t("Si indicás una cantidad, el agente la tiene en cuenta al comparar.", "If you specify a quantity, the agent checks it when comparing quotes.")}</p>

          <PriorityPicker {...picker} />

          <label className="comparison-currency">
            {t("Moneda de comparación", "Comparison currency")}
            <select
              value={currency}
              disabled={busy !== ""}
              aria-describedby="currency-hint"
              onChange={(e) => {
                const value = e.target.value;
                setCurrency(value === "ARS" || value === "USD" ? value : "");
              }}
            >
              <option value="">{t("Automática (según los presupuestos)", "Automatic (based on the quotes)")}</option>
              <option value="ARS">{t("Pesos argentinos (ARS)", "Argentine pesos (ARS)")}</option>
              <option value="USD">{t("Dólares estadounidenses (USD)", "US dollars (USD)")}</option>
            </select>
          </label>
          <p className="hint" id="currency-hint">
            {t("Para convertir, usamos la tasa de referencia de ", "Currency conversions use the reference rate from ")}<a href="https://www.exchangerate-api.com">ExchangeRate-API</a>.
          </p>

          <div className="actions">
            <button className="btn primary" type="submit" disabled={busy !== "" || !preference}>
              {busy === "compare" ? t("Comparando…", "Comparing…") : t("Comparar presupuestos", "Compare quotes")}
            </button>
            <button className="btn secondary" type="button" disabled={busy !== "" || !preference} onClick={() => compare("demo")}>
              {t("Ver demo con 5 presupuestos", "Try the five-quote demo")}
            </button>
            <button className="btn secondary" type="button" disabled={busy !== ""} onClick={clear}>{t("Vaciar", "Clear")}</button>
            <p className="hint">{t("Lo que subas se envía al agente para compararlo.", "Files you upload are sent to the agent for comparison.")}</p>
          </div>
        </form>
      </div>

      <p className="sr-only" role="status">{announcement}</p>
      <section
        className="result"
        ref={result}
        tabIndex={-1}
        aria-label={t("Resultado de la comparación", "Comparison results")}
        aria-busy={busy === "compare" || busy === "rerank"}
      >
        {busy === "compare" ? (
          <>
            <h2>{t("Comparando…", "Comparing…")}</h2>
            <p className="hint">{t("Los archivos pueden tardar unos segundos en leerse.", "Reading the files may take a few seconds.")}</p>
            <Ghosts reading />
          </>
        ) : !reply ? (
          <>
            <h2>{error ? t("No salió la comparación", "Could not compare the quotes") : t("Acá aparece quién conviene", "See the recommended supplier here")}</h2>
            <p className={error ? "note bad" : "hint"}>
              {error || t("Subí los presupuestos y tocá «Comparar presupuestos».", "Upload your quotes and select “Compare quotes.”")}
            </p>
            <Ghosts />
          </>
        ) : !data ? (
          <>
            <p className={reply.status === "api_error" ? "note bad" : "note"}>{replyMessage(reply, locale)}</p>
            {agentDetails && (
              <details className="hint"><summary>Original agent response (Spanish)</summary><p>{agentDetails}</p></details>
            )}
          </>
        ) : (
          <>
          {savedComparison && <SaveStatus locale={locale} data={savedComparison} />}
          {canReorder && (
            <details className="card result-priorities">
              <summary>{t("Cambiar prioridad del ranking", "Change ranking priority")}</summary>
              <PriorityPicker {...picker} />
              <button type="button" className="btn secondary small" disabled={busy !== "" || !rankingChanged} onClick={changeRanking}>
                {busy === "rerank" ? t("Reordenando…", "Updating…") : t("Actualizar ranking", "Update ranking")}
              </button>
            </details>
          )}
          <Results
            locale={locale}
            reply={reply}
            data={data}
            busy={busy}
            settled={settled}
            answer={answer}
            error={error}
            outcome={outcome}
            respond={respond}
          />
          </>
        )}
      </section>
    </div>
  );
}
