"use client";

import { FileSpreadsheet, FileText, RotateCcw } from "lucide-react";
import { useState } from "react";
import { ars, pts, quantity, quotes } from "../../lib/data";

const [ofimax, papelera, norte] = quotes;
const beforeVat = papelera.unit * quantity;

// The hook: the lowest unit price turns out to be the highest total.
// Markup rests in the final state; CSS plays the story from the start.
export function Trap() {
  const [run, setRun] = useState(0);
  return (
    <figure className="trap">
      <ul className="slips" key={run}>
        <li className="slip trapped">
          <p className="file"><FileText aria-hidden="true" /> presupuesto-papelera-sur.pdf</p>
          <h2>{papelera.name}</h2>
          <p className="unit"><b>{ars(papelera.unit)}</b> por resma</p>
          <p className="total">
            Total
            <span className="roll">
              <s aria-hidden="true">{ars(beforeVat)}</s>
              <strong>{ars(papelera.total)}</strong>
            </span>
          </p>
          <p className="terms">Llega en {papelera.days} días. Pago a {papelera.pay}.</p>
          <p className="tags">
            <span className="tag lure" aria-hidden="true">Parece el más barato</span>
            <span className="tag bad">Es el más caro</span>
          </p>
          <span className="stamp">Sin IVA: +21%</span>
        </li>
        <li className="slip winner">
          <p className="file"><FileSpreadsheet aria-hidden="true" /> lista-ofimax.xlsx</p>
          <h2>{ofimax.name}</h2>
          <p className="unit"><b>{ars(ofimax.unit)}</b> por resma</p>
          <p className="total">Total <strong>{ars(ofimax.total)}</strong></p>
          <p className="terms">Llega en {ofimax.days} días. Pago {ofimax.pay}.</p>
          <p className="tags"><span className="tag good">Conviene: {pts(ofimax.score)} puntos</span></p>
        </li>
        <li className="slip third">
          <p className="file"><FileText aria-hidden="true" /> cotizacion-norte.pdf</p>
          <h2>{norte.name}</h2>
          <p className="unit"><b>{ars(norte.unit)}</b> por resma</p>
          <p className="total">Total <strong>{ars(norte.total)}</strong></p>
          <p className="terms">Llega en {norte.days} días. Pide {norte.pay}.</p>
          <p className="tags"><span className="tag">Sale menos, pero tarda</span></p>
        </li>
      </ul>
      <figcaption>
        <span>Ejemplo: {quantity} resmas A4. Proveedores ficticios.</span>
        <button type="button" className="replay" onClick={() => setRun(run + 1)}>
          <RotateCcw aria-hidden="true" /> Ver de nuevo
        </button>
      </figcaption>
    </figure>
  );
}
