import { sitePaths, translator, type Locale } from "../../lib/i18n";
import { Check, FileSpreadsheet, FileText, Plus } from "lucide-react";
import type { CSSProperties } from "react";
import { agentUrl, ars, pts, quantity, quotes, repoUrl, scoreWeights } from "../../lib/data";
import { Actions } from "./client";
import { ExamplePrompt } from "./ExamplePrompt";

const [ofimax, papelera, norte] = quotes;

export function HowItWorks({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section id="como" className="block">
      <h2>{t("De tres mails sueltos a una orden enviada", "From scattered emails to a purchase order")}</h2>
      <ol className="flow">
        <li className="card step-paste">
          <h3>{t("Mandás los presupuestos", "Upload your supplier quotes")}</h3>
          <p>{t("Subís lo que te pasaron los proveedores: PDF, Excel o PNG. Entre 2 y 5, para una misma compra.", "Upload two to five supplier quotes for the same purchase. PDF, Excel and PNG are supported.")}</p>
          <ul className="frag sent-files">
            <li><FileText aria-hidden="true" /> presupuesto-papelera-sur.pdf</li>
            <li><FileSpreadsheet aria-hidden="true" /> lista-ofimax.xlsx</li>
            <li><FileText aria-hidden="true" /> cotizacion-norte.pdf</li>
          </ul>
        </li>
        <li className="card step-level">
          <h3>{t("Los pone en la misma vara", "Compare on equal terms")}</h3>
          <p>{t("Una sola moneda y con IVA. Si un presupuesto no dice la tasa, usa 21%.", "See totals in a single currency, including VAT. If the quote omits the VAT rate, the comparison uses 21%.")}</p>
          <div className="frag">
            <table>
              <thead>
                <tr><th>{t("Proveedor", "Supplier")}</th><th className="num unit">{t("Unitario", "Unit price")}</th><th>{t("IVA", "VAT")}</th><th className="num">{t("Total con IVA", "Total incl. VAT")}</th></tr>
              </thead>
              <tbody>
                {[papelera, ofimax, norte].map((q) => (
                  <tr key={q.name}>
                    <td>{q.name}</td>
                    <td className="num unit">{ars(q.unit, locale)}</td>
                    <td>{q.iva === "incluido" ? t("incluido", "included") : <mark>{t("se suma 21%", "add 21%")}</mark>}</td>
                    <td className="num"><strong>{ars(q.total, locale)}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </li>
        <li className="card step-pick">
          <h3>{t("Elige y te explica por qué", "See the recommendation and why it won")}</h3>
          <p>{t("Ves los puntos de cada uno y qué le falta a cada presupuesto.", "See each supplier’s score and any missing information.")}</p>
          <div className="frag verdict">
            <p><strong>{t(`Conviene ${ofimax.name}`, `Recommended: ${ofimax.name}`)}</strong><b>{pts(ofimax.score, locale)}</b></p>
            <p>{t("Es el que entrega antes.", "It has the shortest delivery time.")}</p>
            <p className="warn">{t(`${norte.name} no dice hasta cuándo vale.`, `${norte.name} doesn’t state when its quote expires.`)}</p>
          </div>
        </li>
        <li className="card step-send">
          <h3>{t("Confirmás y sale la orden", "Approve the purchase order")}</h3>
          <p>{t("Respondés «confirmo», se envía por mail y recibís el ID de envío como constancia.", "Review the order and approve it before sending. If it’s emailed, you’ll receive a delivery ID.")}</p>
          <div className="frag chat">
            <p className="me">{t("confirmo", "Confirm")}</p>
            <p className="agent"><Check aria-hidden="true" /> {t(`Enviada para ${ofimax.name}. Número de orden e ID de envío.`, `Sent to ${ofimax.name}. Order number and delivery ID.`)}</p>
          </div>
        </li>
      </ol>
    </section>
  );
}

export function Score({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const weights = scoreWeights(locale);
  return (
    <section id="puntaje" className="block">
      <h2>{t("El más barato puede salir tercero", "The cheapest quote can rank third")}</h2>
      <p className="intro">
        {t(`Cada presupuesto suma hasta 100 puntos con la misma fórmula. ${norte.name} cobra menos, pero tarda ${norte.days} días y pide la mitad por adelantado.`, `Each quote can earn up to 100 points using the same scorecard. ${norte.name} charges less, but takes ${norte.days} days and asks for half up front.`)}
      </p>
      <div className="card score-card">
        <ul className="stacks">
          {quotes.map((q) => (
            <li key={q.name}>
              <span className="who">{q.name}<small>{ars(q.total, locale)}</small></span>
              <span
                className="stack"
                role="img"
                aria-label={weights.map((w) => `${w.label}: ${pts(q.parts[w.key], locale)} ${t("de", "out of")} ${w.max}`).join(", ")}
              >
                {weights.map((w) => (
                  <i key={w.key} className={w.key} style={{ "--p": `${q.parts[w.key]}%` } as CSSProperties} />
                ))}
              </span>
              <b>{pts(q.score, locale)}</b>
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
    </section>
  );
}

const faqsEs = [
  ["¿Puede mandar una orden sin que yo quiera?",
   "No. Primero te muestra la comparación y espera tu confirmación. Si no respondés, la orden pendiente vence a los 30 minutos."],
  ["¿Le escribe a cualquier proveedor?",
   "No. El agente solo envía a direcciones que autorizó quien lo administra, o a una casilla de prueba. Así nadie lo usa para mandar mails a terceros."],
  ["¿Qué pasa si un presupuesto viene incompleto?",
   "Te marca qué falta y lo tiene en cuenta en el puntaje. Si está vencido o no cubre la cantidad que pediste, no puede ganar."],
  ["¿Y si me cotizan en dólares?",
   "Pasa todo a una misma moneda. Podés indicarle la cotización del dólar; si no, usa una de referencia."],
  ["¿Cuántas órdenes puedo mandar?", "Hasta 3 por hora y 20 por día por usuario."],
];

const faqsEn = [
  ["Can it send an order without my approval?",
   "It shows the comparison first and waits for your confirmation. Pending orders expire after 30 minutes."],
  ["Can it email any supplier?",
   "It can email recipients approved by the administrator or a test inbox."],
  ["What happens if a quote is incomplete?",
   "Missing details are flagged and affect the score. Expired quotes or quotes that fall short of the requested quantity cannot win."],
  ["What if suppliers quote in US dollars?",
   "It compares everything in the same currency. You can provide an exchange rate or use a reference rate."],
  ["How many orders can I send?", "Up to 3 per hour and 20 per day per user."],
];

export function Faq({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section id="preguntas" className="block faq">
      <h2>{t("Antes de confiarle una compra", "Common questions before you order")}</h2>
      <div className="card">
        {(locale === "en" ? faqsEn : faqsEs).map(([q, a]) => (
          <details key={q}>
            <summary>{q}<Plus aria-hidden="true" /></summary>
            <p>{a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

export function Close({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section className="close">
      <h2>{t("Probalo con tu próxima compra", "Try it for your next purchase")}</h2>
      <p>{t("Subí los presupuestos de tu compra o mirá quién gana en la demo con cinco presupuestos.", "Upload your supplier quotes or see which supplier wins in the five-quote demo.")}</p>
      <Actions locale={locale} />
    </section>
  );
}

export function Footer({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <footer>
      <span>{t("Deal Hunter Agent. Responde en español.", "Deal Hunter Agent.")}</span>
      <a href={sitePaths(locale).privacy}>{t("Privacidad", "Privacy")}</a>
      <a href={repoUrl} target="_blank" rel="noreferrer">{t("Código en GitHub", "Source on GitHub")}</a>
    </footer>
  );
}

export function AgentBand({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section className="agent-band">
      <div>
        <h2>{t("También es un agente en ASI:One", "Deal Hunter is also on ASI:One")}</h2>
        <p>
          {t("Deal Hunter está publicado en Agentverse, de Fetch.ai, y habla el Chat Protocol: desde ASI:One le\n          escribís en castellano. Si no tenés todos los presupuestos juntos, te pregunta de a uno. Si no tenés ninguno, te arma tres de prueba. Para mandar la orden, respondé\n          «confirmo» en el chat del agente.", "Find Deal Hunter on Fetch.ai’s Agentverse. In the ASI:One chat, send your quotes in Spanish. If you do not have them all at once, it asks one question at a time. If you have none, it can build three sample quotes. Reply “confirmo” when you’re ready to send the order.")}
        </p>
        <ExamplePrompt locale={locale} tone="band" />
      </div>
      <div className="actions">
        <a className="btn light" href={agentUrl} target="_blank" rel="noreferrer">{t("El agente", "Open the agent")}</a>
        <a className="btn outline" href={repoUrl} target="_blank" rel="noreferrer">{t("El código", "View source code")}</a>
      </div>
    </section>
  );
}
