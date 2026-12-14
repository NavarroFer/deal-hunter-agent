import { daysLabel, translator, type Locale } from "../../lib/i18n";
import { BarChart3, FileText, Home, Send, Users } from "lucide-react";
import { ars, pts, quantity, quotes } from "../../lib/data";
import { Actions, ConfirmOrder } from "./client";
import { Trap } from "./trap";

const winner = quotes[0];
const saving = Math.max(...quotes.map((q) => q.total)) - winner.total;

export function Hero({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section className="hero">
      <div className="hero-copy">
        <h1>
          {locale === "en" ? (
            <>The lowest price<br />turned out to be{" "}<span className="hook">the most expensive.</span></>
          ) : (
            <>El precio más bajo{" "}<span className="hook">era el más caro.</span></>
          )}
        </h1>
        <p className="lede">
          {t("Uno cotiza sin IVA, otro pide la mitad por adelantado, otro tarda una semana. Deal Hunter los pone en\n          la misma vara, elige uno y te deja la orden de compra lista para confirmar.", "One supplier leaves out VAT, another asks for half up front, and a third takes a week to deliver. Deal Hunter compares them on equal terms, recommends a supplier, and prepares the purchase order for your approval.")}
        </p>
        <Actions locale={locale} />
      </div>
      <Trap locale={locale} />
    </section>
  );
}

export function Result({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <section className="block demo">
      <h2>{t("Subís los archivos y la cuenta sale hecha", "Upload the quotes and get a clear comparison")}</h2>
      <p className="intro">{t("Quién conviene, cuánto pagás con IVA y la orden esperando tu confirmación.", "See who comes out ahead, what each quote costs including VAT, and the order ready for your approval.")}</p>
      <figure className="dash">
        <div className="dash-frame">
          <div className="rail" aria-hidden="true">
            <Home /><FileText /><Users /><BarChart3 /><Send />
          </div>
          <div className="dash-body">
            <div className="stats">
              <p><span>{t("Conviene", "Recommended")}</span><strong>{winner.name}</strong></p>
              <p><span>{t("Total con IVA", "Total incl. VAT")}</span><strong>{ars(winner.total, locale)}</strong></p>
              <p><span>{t("Frente al más caro", "Compared with the highest quote")}</span><strong>−{ars(saving, locale)}</strong></p>
              <p><span>{t("Entrega", "Delivery")}</span><strong>{daysLabel(winner.days, locale)}</strong></p>
            </div>
            <div className="dash-grid">
              <div className="card table-card">
                <table>
                  <thead>
                    <tr><th>{t("Proveedor", "Supplier")}</th><th className="num">{t("Total con IVA", "Total incl. VAT")}</th><th className="num">{t("Puntos", "Score")}</th></tr>
                  </thead>
                  <tbody>
                    {quotes.map((q, i) => (
                      <tr key={q.name} className={i === 0 ? "win" : ""}>
                        <td>{q.name}</td>
                        <td className="num">{ars(q.total, locale)}</td>
                        <td className="num">{pts(q.score, locale)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="card bars" role="img" aria-label={quotes.map((q) => `${q.name}: ${pts(q.score, locale)} ${t("puntos", "points")}`).join(". ")}>
                {quotes.map((q) => (
                  <div key={q.name}>
                    <b>{pts(q.score, locale)}</b>
                    <em><i style={{ height: `${q.score}%` }} /></em>
                    <span>{q.name.split(" ").at(-1)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
        <div className="float card">
          <p><strong>{t(`Orden lista para ${winner.name}`, `Purchase order ready for ${winner.name}`)}</strong></p>
          <ConfirmOrder locale={locale} />
        </div>
        <figcaption>{t(`Vista ilustrativa. Ejemplo: ${quantity} resmas A4. Proveedores ficticios.`, `Illustration: ${quantity} reams of A4 paper. Suppliers are fictional.`)}</figcaption>
      </figure>
    </section>
  );
}
