import { BarChart3, FileText, Home, Send, Users } from "lucide-react";
import { ars, pts, quotes, weights } from "../../lib/data";
import { Actions, ConfirmOrder } from "./client";

const winner = quotes[0];
const saving = Math.max(...quotes.map((q) => q.total)) - winner.total;
const sample = "Ejemplo: 200 resmas A4. Proveedores ficticios.";

export function PanelHero() {
  return (
    <section className="hero hero-panel">
      <div className="panel-copy">
        <h1>Compará presupuestos y mandá la orden, en un chat.</h1>
        <p className="lede">
          Pegá de 2 a 5 presupuestos. Deal Hunter los pone en igualdad de condiciones, elige uno y te deja la
          orden de compra lista para confirmar.
        </p>
        <Actions />
      </div>

      <figure className="dash">
        <div className="dash-frame">
          <nav className="rail" aria-hidden="true">
            <Home /><FileText /><Users /><BarChart3 /><Send />
          </nav>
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
        <figcaption>Vista ilustrativa. {sample}</figcaption>
      </figure>
    </section>
  );
}

export function TablaHero() {
  return (
    <section className="hero hero-tabla">
      <h1>El más barato no salió campeón.</h1>
      <div className="tabla-intro">
        <p className="lede">
          Distribuidora Norte cobra menos, pero tarda 7 días y pide la mitad por adelantado. Deal Hunter suma
          precio, entrega, pago y datos, y te dice a quién comprarle.
        </p>
        <Actions />
      </div>
      <div className="league-wrap">
        <table className="league">
          <caption>Tabla de posiciones de la compra</caption>
          <thead>
            <tr>
              <th className="pos">Pos</th>
              <th>Proveedor</th>
              {weights.map((w) => <th key={w.key} className="num part">{w.key === "datos" ? "Datos" : w.label}<small>/{w.max}</small></th>)}
              <th className="num">Pts</th>
            </tr>
          </thead>
          <tbody>
            {quotes.map((q, i) => (
              <tr key={q.name} className={i === 0 ? "champion" : ""}>
                <td className="pos">{i + 1}</td>
                <th scope="row">
                  {q.name}
                  <small>{ars(q.total)} · {q.days} días · {q.pay}{q.note ? ` · ${q.note}` : ""}</small>
                </th>
                {weights.map((w) => <td key={w.key} className="num part">{pts(q.parts[w.key])}</td>)}
                <td className="num total">{pts(q.score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="tabla-foot">
        <ConfirmOrder label={`Confirmar la orden a ${winner.name}`} />
        <p className="sample">{sample}</p>
      </div>
    </section>
  );
}

export function TalonarioHero() {
  return (
    <section className="hero hero-talonario">
      <div className="talo-copy">
        <h1>Pegás los presupuestos. Te devuelve la orden hecha.</h1>
        <p className="lede">
          Sin planilla y sin pasar números a mano. Elige proveedor, escribe la orden de compra y la manda por mail
          cuando vos decís.
        </p>
        <Actions />
      </div>
      <figure className="pad">
        <div className="sheet">
          <header>
            <strong>Orden de compra</strong>
            <span>Ejemplo</span>
          </header>
          <dl>
            <div><dt>Proveedor</dt><dd>{winner.name}</dd></div>
            <div><dt>Detalle</dt><dd>Resma A4 75g</dd></div>
            <div><dt>Cantidad</dt><dd>200</dd></div>
            <div><dt>Precio unitario</dt><dd>{ars(winner.unit)} (IVA {winner.iva})</dd></div>
            <div><dt>Total</dt><dd>{ars(winner.total)}</dd></div>
            <div><dt>Entrega</dt><dd>{winner.days} días</dd></div>
            <div><dt>Forma de pago</dt><dd>{winner.pay}</dd></div>
          </dl>
          <p className="why">
            Ganó con {pts(winner.score)} puntos de 100. {quotes[1].name}: {pts(quotes[1].score)}. {quotes[2].name}: {pts(quotes[2].score)}.
          </p>
          <ConfirmOrder stamp="Confirmada" />
        </div>
        <figcaption>{sample}</figcaption>
      </figure>
    </section>
  );
}

export function AficheHero() {
  return (
    <section className="hero hero-afiche">
      <h1>
        <span>¿Tres precios?</span>
        <span className="shout">Uno gana.</span>
      </h1>
      <ol className="slabs">
        {quotes.map((q, i) => (
          <li key={q.name} className={i === 0 ? "win" : ""}>
            <strong>{q.name}</strong>
            <b>{ars(q.total)}</b>
            <span>{q.days} días · {q.pay} · {pts(q.score)} puntos</span>
          </li>
        ))}
      </ol>
      <div className="afiche-foot">
        <p className="lede">
          Deal Hunter compara de 2 a 5 presupuestos, elige con una cuenta que podés revisar y manda la orden de
          compra cuando la confirmás.
        </p>
        <div>
          <Actions />
          <ConfirmOrder label={`Comprarle a ${winner.name}`} />
        </div>
      </div>
      <p className="sample">{sample}</p>
    </section>
  );
}
