import { BarChart3, FileText, Home, Send, Users } from "lucide-react";
import { ars, pts, quantity, quotes } from "../../lib/data";
import { Actions, ConfirmOrder } from "./client";
import { Trap } from "./trap";

const winner = quotes[0];
const saving = Math.max(...quotes.map((q) => q.total)) - winner.total;

export function Hero() {
  return (
    <section className="hero">
      <div className="hero-copy">
        <h1>El precio más bajo <span className="hook">era el más caro.</span></h1>
        <p className="lede">
          Uno cotiza sin IVA, otro pide la mitad por adelantado, otro tarda una semana. Deal Hunter los pone en
          la misma vara, elige uno y te deja la orden de compra lista para confirmar.
        </p>
        <Actions />
      </div>
      <Trap />
    </section>
  );
}

export function Result() {
  return (
    <section className="block demo">
      <h2>Subís los archivos y la cuenta sale hecha</h2>
      <p className="intro">Quién conviene, cuánto pagás con IVA y la orden esperando tu confirmación.</p>
      <figure className="dash">
        <div className="dash-frame">
          <div className="rail" aria-hidden="true">
            <Home /><FileText /><Users /><BarChart3 /><Send />
          </div>
          <div className="dash-body">
            <div className="stats">
              <p><span>Conviene</span><strong>{winner.name}</strong></p>
              <p><span>Total con IVA</span><strong>{ars(winner.total)}</strong></p>
              <p><span>Frente al más caro</span><strong>−{ars(saving)}</strong></p>
              <p><span>Entrega</span><strong>{winner.days} días</strong></p>
            </div>
            <div className="dash-grid">
              <div className="card table-card">
                <table>
                  <thead>
                    <tr><th>Proveedor</th><th className="num">Total con IVA</th><th className="num">Puntos</th></tr>
                  </thead>
                  <tbody>
                    {quotes.map((q, i) => (
                      <tr key={q.name} className={i === 0 ? "win" : ""}>
                        <td>{q.name}</td>
                        <td className="num">{ars(q.total)}</td>
                        <td className="num">{pts(q.score)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="card bars" role="img" aria-label={quotes.map((q) => `${q.name}: ${pts(q.score)} puntos`).join(". ")}>
                {quotes.map((q) => (
                  <div key={q.name}>
                    <b>{pts(q.score)}</b>
                    <em><i style={{ height: `${q.score}%` }} /></em>
                    <span>{q.name.split(" ").at(-1)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
        <div className="float card">
          <p><strong>Orden lista para {winner.name}</strong></p>
          <ConfirmOrder />
        </div>
        <figcaption>Vista ilustrativa. Ejemplo: {quantity} resmas A4. Proveedores ficticios.</figcaption>
      </figure>
    </section>
  );
}
