"use client";

import { translator, type Locale } from "../../lib/i18n";
import { Paperclip, Send } from "lucide-react";
import { type DragEvent, type FormEvent, useEffect, useRef, useState } from "react";
import { attach, type Attachment, MAX_DATA, MAX_FILES, rejection } from "./files";
import { replyDetails, replyMessage } from "./resultCopy";
import { money, type Ranking, type Reply, Results } from "./Results";
import { SaveStatus } from "./SaveStatus";
import { Upload } from "./Upload";
import { priorityPresets, toPreference, type Preference, type Priority, type ScoreWeights } from "../../lib/data";
import { PriorityPicker } from "./PriorityPicker";

type ComparisonCurrency = "" | "ARS" | "USD";
type Line = { role: "agent" | "me"; text: string };

async function ask(locale: Locale, {
  mode = "standard", text = "", files = [], currency, preference, revision, comparisonId,
}: {
  mode?: "standard" | "live" | "demo" | "rerank";
  text?: string;
  files?: Attachment[];
  currency?: ComparisonCurrency;
  preference?: Preference | null;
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

function sameWeights(left: ScoreWeights, right?: ScoreWeights) {
  return (Object.keys(left) as (keyof ScoreWeights)[]).every((key) => left[key] === right?.[key]);
}

function clean(text: string) {
  return text.replace(/^### .*\n+/, "").trim();
}

function spoken(reply: Reply, locale: Locale) {
  const t = translator(locale);
  const step = reply.intake?.step;
  if (locale === "en" && step === "need") return "What do you need to buy? Tell me the item and the quantity. For example: 200 reams of A4 paper.";
  if (locale === "en" && step === "source") return `Noted: ${reply.intake?.need}. Do you have the quotes, or should I build three samples?`;
  if (locale === "en" && step === "quote" && (reply.intake?.collected ?? 0) === 0) return "Paste or attach the first quote.";
  if (locale === "en" && step === "quote") return `Got ${reply.intake?.suppliers[0] ?? "the first one"}. Send me the second.`;
  if (reply.data && /sigue pendiente la orden/i.test(reply.text)) {
    return t("Sigue pendiente la orden. Abajo podés confirmar o cancelar.", "The order is still waiting. You can confirm or cancel below.");
  }
  if (reply.data) return t("Listo. Abajo está quién conviene.", "Done. The recommendation is below.");
  if (reply.status === "awaiting_confirmation") {
    return t("Sigue pendiente la orden. Abajo podés confirmar o cancelar.", "The order is still waiting. You can confirm or cancel below.");
  }
  return locale === "en" ? replyMessage(reply, locale) : clean(reply.text);
}

export function TryAgent({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const [files, setFiles] = useState<File[]>([]);
  const [need, setNeed] = useState("");
  const [currency, setCurrency] = useState<ComparisonCurrency>("");
  const [priority, setPriority] = useState<Priority>("balanced");
  const [custom, setCustom] = useState<ScoreWeights>(priorityPresets.balanced);
  const [priorityEdited, setPriorityEdited] = useState(false);
  const [rejected, setRejected] = useState("");
  const [over, setOver] = useState(false);
  const [reply, setReply] = useState<Reply | null>(null);
  const [savedComparison, setSavedComparison] = useState<Ranking | null>(null);
  const [answer, setAnswer] = useState<Reply | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "compare" | "answer" | "chat" | "rerank">("");
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [chatFile, setChatFile] = useState<File | null>(null);
  const [upload, setUpload] = useState(false);
  const result = useRef<HTMLElement>(null);
  const outcome = useRef<HTMLDivElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const started = useRef(false);
  const activeRevision = useRef<string | undefined>(undefined);
  const intake = reply?.intake;
  const ranking = Boolean(reply?.data);
  const preference = toPreference(priority, custom);
  const picker = {
    locale, priority, custom, disabled: busy !== "",
    onPriority: (next: Priority) => { setPriority(next); setPriorityEdited(true); },
    onCustom: (next: ScoreWeights) => { setCustom(next); setPriorityEdited(true); },
  };

  useEffect(() => {
    if (answer) outcome.current?.focus();
  }, [answer]);

  useEffect(() => {
    log.current?.lastElementChild?.scrollIntoView({ block: "nearest" });
  }, [lines, busy]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    void talk("hola", [], true);
  }, []);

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

  function receive(next: Reply) {
    setReply(next);
    setLines((current) => [...current, { role: "agent", text: spoken(next, locale) }]);
    if (next.intake?.need && !need) setNeed(next.intake.need);
    if (next.data && next.status !== "demo") {
      activeRevision.current = next.data.comparison_revision;
      setSavedComparison(next.data.sample ? null : next.data);
    }
    const weights = next.data?.weights;
    if (weights) {
      const preset = (Object.keys(priorityPresets) as (keyof typeof priorityPresets)[]).find(
        (key) => sameWeights(priorityPresets[key], weights),
      );
      setPriority(preset ?? "custom");
      if (!preset) setCustom(weights);
    }
  }

  async function talk(text: string, attached: Attachment[] = [], silent = false, shown = text) {
    setBusy("chat");
    setError("");
    if (!silent && (shown || attached.length)) {
      setLines((current) => [...current, { role: "me", text: shown || attached.map((file) => file.name).join(", ") }]);
    }
    try {
      const next = await ask(locale, {
        text, files: attached, preference: !silent && priorityEdited ? preference : null,
      });
      receive(next);
      setAnswer(null);
      if (next.data) showResult();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  async function send(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if ((!text && !chatFile) || !preference) return;
    let attached: Attachment[] = [];
    if (chatFile) {
      const problem = rejection(chatFile, locale);
      if (problem) {
        setRejected(problem);
        return;
      }
      attached = [await attach(chatFile, locale)];
    }
    setDraft("");
    setChatFile(null);
    setRejected("");
    await talk(text, attached);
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
        const next = await ask(locale, { mode, preference });
        receive(next);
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
      receive(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  function showResult() {
    requestAnimationFrame(() => {
      result.current?.scrollIntoView({ block: "start" });
      result.current?.focus({ preventScroll: true });
    });
  }

  async function restart() {
    setBusy("chat");
    try {
      const reset = await ask(locale, { text: "cancelar", revision: activeRevision.current });
      if (reset.status !== "cancelled") {
        setError(replyMessage(reset, locale));
        setBusy("");
        return;
      }
    } catch (e) {
      setError((e as Error).message);
      setBusy("");
      return;
    }
    activeRevision.current = undefined;
    setFiles([]);
    setNeed("");
    setCurrency("");
    setPriority("balanced");
    setCustom(priorityPresets.balanced);
    setPriorityEdited(false);
    setRejected("");
    setError("");
    setReply(null);
    setSavedComparison(null);
    setAnswer(null);
    setDraft("");
    setChatFile(null);
    setUpload(false);
    setLines([]);
    await talk("hola", [], true);
  }

  async function respond(word: "confirmo" | "cancelar") {
    setBusy("answer");
    setError("");
    try {
      const next = await ask(locale, { text: word, revision: reply?.data?.comparison_revision });
      setAnswer(next);
      if (next.status !== "send_failed") activeRevision.current = undefined;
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
      if (next.status !== "demo") activeRevision.current = next.data.comparison_revision;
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
  const rankingChanged = !!requestedWeights && !sameWeights(requestedWeights, data?.weights);
  const announcement = busy === "compare" ? t("Comparando…", "Comparing…")
    : busy === "rerank" ? t("Reordenando…", "Updating ranking…") : busy === "chat" ? t("Estoy leyendo…", "Reading…") : error || title || (reply ? replyMessage(reply, locale) : "");
  const step = ranking ? "rank" : intake?.step ?? "need";
  const placeholder = step === "need"
    ? t("200 resmas A4", "200 reams of A4 paper")
    : step === "source"
      ? t("tengo presupuestos", "I have the quotes")
      : t("Pegá el presupuesto o adjuntalo", "Paste the quote or attach it");
  const initialPriority = (
    <details className="initial-priority">
      <summary>{t("Prioridad de compra (opcional)", "Purchase priority (optional)")}</summary>
      <PriorityPicker {...picker} />
    </details>
  );

  return (
    <div className="try-grid">
      <div className="stage">
        <section className="talk panel" aria-label={t("Conversación con el agente", "Conversation with the agent")}>
          <ol className="steps" aria-label={t("En qué paso estás", "Where you are")}>
            <li className={step === "need" ? "on" : "done"} aria-current={step === "need" ? "step" : undefined}>
              <span className="n">1</span>
              <span>{t("Qué comprás", "What you need")}</span>
            </li>
            <li className={step === "source" || step === "quote" || step === "more" ? "on" : ranking ? "done" : ""} aria-current={step === "source" || step === "quote" || step === "more" ? "step" : undefined}>
              <span className="n">2</span>
              <span>{t("Presupuestos", "Quotes")}</span>
            </li>
            <li className={ranking ? "on" : ""} aria-current={ranking ? "step" : undefined}>
              <span className="n">3</span>
              <span>{t("Quién conviene", "Who wins")}</span>
            </li>
          </ol>

          <div className="talk-log" ref={log} aria-live="polite">
            {lines.map((line, i) => (
              <div key={`${line.role}-${i}`} className={line.role === "me" ? "turn me" : "turn agent"}>
                <span className="who">{line.role === "me" ? t("Vos", "You") : "Deal Hunter"}</span>
                <div className={line.role === "me" ? "bubble me" : "bubble agent"}>
                  {line.text.split(/\n+/).map((part, n) => <p key={n}>{part}</p>)}
                </div>
              </div>
            ))}
            {busy === "chat" && (
              <div className="turn agent">
                <span className="who">Deal Hunter</span>
                <div className="bubble agent pending"><p>{t("Estoy leyendo…", "Reading…")}</p></div>
              </div>
            )}
          </div>

          {!ranking && (
            <>
              {!upload && step !== "need" && initialPriority}
              {step === "source" && (
                <div className="choices">
                  <button className="btn primary" type="button" disabled={busy !== "" || !preference} onClick={() => void talk("armame tres de prueba", [], false, t("Armame tres de prueba", "Build three sample quotes"))}>
                    {t("Armame tres de prueba", "Build three sample quotes")}
                  </button>
                  <button className="btn secondary" type="button" disabled={busy !== "" || !preference} onClick={() => void talk("tengo presupuestos", [], false, t("Tengo presupuestos", "I have quotes"))}>
                    {t("Tengo presupuestos", "I have quotes")}
                  </button>
                </div>
              )}

              <form className="composer" onSubmit={(event) => void send(event)}>
                <label className="sr-only" htmlFor="talk">{t("Tu respuesta", "Your answer")}</label>
                {step === "quote" || step === "more" ? (
                  <textarea
                    id="talk"
                    rows={3}
                    value={draft}
                    disabled={busy !== ""}
                    placeholder={placeholder}
                    onChange={(e) => setDraft(e.target.value)}
                  />
                ) : (
                  <input
                    id="talk"
                    value={draft}
                    disabled={busy !== ""}
                    placeholder={placeholder}
                    onChange={(e) => setDraft(e.target.value)}
                  />
                )}
                <div className="composer-actions">
                  {(step === "quote" || step === "more") && (
                    <label className="btn secondary small attach">
                      <Paperclip aria-hidden="true" />
                      {chatFile ? chatFile.name : t("Adjuntar", "Attach")}
                      <input
                        className="sr-only"
                        type="file"
                        accept=".pdf,.xlsx,.xls,.csv,.txt,.md,.png"
                        disabled={busy !== ""}
                        onChange={(e) => {
                          setChatFile(e.target.files?.[0] ?? null);
                          e.target.value = "";
                        }}
                      />
                    </label>
                  )}
                  <button className="btn primary" type="submit" disabled={busy !== "" || !preference || (!draft.trim() && !chatFile)}>
                    {t("Enviar", "Send")} <Send aria-hidden="true" />
                  </button>
                </div>
              </form>
            </>
          )}

          {rejected && <p className="note bad" role="alert">{rejected}</p>}
          {error && !ranking && <p className="note bad" role="alert">{error}</p>}

          <div className="talk-foot">
            <button className="textish" type="button" onClick={() => setUpload((open) => !open)}>
              {upload ? t("Volver a la conversación", "Back to the conversation") : t("Ya tengo los archivos, los subo juntos", "I already have the files")}
            </button>
            <button className="textish" type="button" disabled={busy !== ""} onClick={() => void restart()}>
              {t("Empezar de nuevo", "Start over")}
            </button>
          </div>
        </section>

        {upload && (
          <form
            className={over ? "panel over upload-panel" : "panel upload-panel"}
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

            {!ranking && initialPriority}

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
            </div>
          </form>
        )}
      </div>

      <p className="sr-only" role="status">{announcement}</p>
      {ranking || busy === "compare" || error && upload ? (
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
          ) : !data ? (
            <>
              <p className={error || reply?.status === "api_error" ? "note bad" : "note"}>{error || (reply ? replyMessage(reply, locale) : "")}</p>
              {agentDetails && (
                <details className="hint"><summary>Original agent response (Spanish)</summary><p>{agentDetails}</p></details>
              )}
            </>
          ) : (
            <>
              {savedComparison && <SaveStatus locale={locale} data={savedComparison} />}
              {reply && (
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
                  rankingOptions={canReorder ? (
                    <details className="card result-priorities">
                      <summary>{t("Cambiar prioridad del ranking", "Change ranking priority")}</summary>
                      <PriorityPicker {...picker} />
                      <button type="button" className="btn secondary small" disabled={busy !== "" || !rankingChanged} onClick={changeRanking}>
                        {busy === "rerank" ? t("Reordenando…", "Updating…") : t("Actualizar ranking", "Update ranking")}
                      </button>
                    </details>
                  ) : undefined}
                />
              )}
            </>
          )}
        </section>
      ) : null}
    </div>
  );
}
