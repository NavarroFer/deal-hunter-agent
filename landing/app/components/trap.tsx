"use client";

import { daysLabel, translator, type Locale } from "../../lib/i18n";
import { FileSpreadsheet, FileText, RotateCcw } from "lucide-react";
import { useState } from "react";
import { ars, pts, quantity, quotes } from "../../lib/data";

const [ofimax, papelera, norte] = quotes;
const beforeVat = papelera.unit * quantity;

// The hook: the lowest unit price turns out to be the highest total.
// Markup rests in the final state; CSS plays the story from the start.
export function Trap({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const [run, setRun] = useState(0);
  return (
    <figure className="trap">
      <ul className="slips" key={run}>
        <li className="slip trapped">
          <p className="file"><FileText aria-hidden="true" /> presupuesto-papelera-sur.pdf</p>
          <h2>{papelera.name}</h2>
          <p className="unit"><b>{ars(papelera.unit, locale)}</b>{t(" por resma", " per ream")}</p>
          <p className="total">
            Total
            <span className="roll">
              <s aria-hidden="true">{ars(beforeVat, locale)}</s>
              <strong>{ars(papelera.total, locale)}</strong>
            </span>
          </p>
          <p className="terms">{t("Llega en", "Arrives in")} {daysLabel(papelera.days, locale)}. {t("Pago a 30 días.", "Payment due in 30 days.")}</p>
          <p className="tags">
            <span className="tag lure" aria-hidden="true">{t("Parece el más barato", "Looks cheapest")}</span>
            <span className="tag bad">{t("Es el más caro", "Highest total")}</span>
          </p>
          <span className="stamp">{t("Sin IVA: +21%", "Excl. VAT: +21%")}</span>
        </li>
        <li className="slip winner">
          <p className="file"><FileSpreadsheet aria-hidden="true" /> lista-ofimax.xlsx</p>
          <h2>{ofimax.name}</h2>
          <p className="unit"><b>{ars(ofimax.unit, locale)}</b>{t(" por resma", " per ream")}</p>
          <p className="total">Total <strong>{ars(ofimax.total, locale)}</strong></p>
          <p className="terms">{t("Llega en", "Arrives in")} {daysLabel(ofimax.days, locale)}. {t("Pago contado.", "Pay in full.")}</p>
          <p className="tags"><span className="tag good">{t("Conviene:", "Recommended:")} {pts(ofimax.score, locale)} {t("puntos", "points")}</span></p>
        </li>
        <li className="slip third">
          <p className="file"><FileText aria-hidden="true" /> cotizacion-norte.pdf</p>
          <h2>{norte.name}</h2>
          <p className="unit"><b>{ars(norte.unit, locale)}</b>{t(" por resma", " per ream")}</p>
          <p className="total">Total <strong>{ars(norte.total, locale)}</strong></p>
          <p className="terms">{t("Llega en", "Arrives in")} {daysLabel(norte.days, locale)}. {t("Pide 50% anticipo.", "50% up front.")}</p>
          <p className="tags"><span className="tag">{t("Sale menos, pero tarda", "Costs less, takes longer")}</span></p>
        </li>
      </ul>
      <figcaption>
        <span>{t(`Ejemplo: ${quantity} resmas A4. Proveedores ficticios.`, `Example: ${quantity} reams of A4 paper. Suppliers are fictional.`)}</span>
        <button type="button" className="replay" onClick={() => setRun(run + 1)}>
          <RotateCcw aria-hidden="true" /> {t("Ver de nuevo", "Replay")}
        </button>
      </figcaption>
    </figure>
  );
}
