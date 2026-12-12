import { Plus } from "lucide-react";
import { weights } from "../lib/data";
import Link from "next/link";
import { Actions } from "./components/client";
import { AficheHero, PanelHero, TablaHero, TalonarioHero } from "./components/heroes";

const steps = [
  ["Mandás los presupuestos", "Texto pegado, tabla, CSV, PDF o link. Entre 2 y 5, para una misma compra."],
  ["Los pone en la misma vara", "Una sola moneda y con IVA. Si un presupuesto no dice la tasa, usa 21%."],
  ["Elige y te explica por qué", "Ves la tabla, los puntos de cada uno y qué le falta a cada presupuesto."],
  ["Confirmás y sale la orden", "Respondés «confirmo», se envía por mail y recibís el ID de envío como constancia."],
];

const faqs = [
  ["¿Puede mandar una orden sin que yo quiera?",
   "No. Primero te muestra la comparación y espera que respondas «confirmo». Si no respondés, la orden pendiente vence a los 30 minutos."],
  ["¿Le escribe a cualquier proveedor?",
   "No. El agente solo envía a direcciones que autorizó quien lo administra, o a una casilla de prueba. Así nadie lo usa para mandar mails a terceros."],
  ["¿Qué pasa si un presupuesto viene incompleto?",
   "Te marca qué falta y lo tiene en cuenta en el puntaje. Si está vencido o no cubre la cantidad que pediste, no puede ganar."],
  ["¿Y si me cotizan en dólares?",
   "Pasa todo a una misma moneda. Podés decirle la cotización en el mensaje, por ejemplo «dólar: 1450»; si no, usa una de referencia."],
  ["¿Cuántas órdenes puedo mandar?", "Hasta 3 por hora y 20 por día por usuario."],
];

export default function Page() {
  return (
    <>
      <header className="top">
        <a className="brand" href="#inicio">Deal Hunter</a>
        <nav aria-label="Secciones">
          <a href="#como">Cómo funciona</a>
          <a href="#puntaje">Cómo elige</a>
          <a href="#preguntas">Preguntas</a>
        </nav>
        <Link className="btn primary small" href="/probar">Probar</Link>
      </header>

      <main id="inicio">
        <PanelHero />
        <TablaHero />
        <TalonarioHero />
        <AficheHero />

        <section id="como" className="block">
          <h2>De tres mails sueltos a una orden enviada</h2>
          <ol className="steps">
            {steps.map(([title, body]) => (
              <li key={title}>
                <h3>{title}</h3>
                <p>{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="puntaje" className="block score">
          <div>
            <h2>Elige con una cuenta, no a ojo</h2>
            <p>Cada presupuesto suma hasta 100 puntos. La fórmula es siempre la misma y la podés revisar.</p>
          </div>
          <ul className="weights">
            {weights.map((w) => (
              <li key={w.key}>
                <span className="w-name">{w.label}</span>
                <span className="w-max">{w.max}</span>
                <span className="w-bar" aria-hidden="true"><i style={{ width: `${w.max * 2}%` }} /></span>
                <span className="w-rule">{w.rule}</span>
              </li>
            ))}
          </ul>
        </section>

        <section id="preguntas" className="block faq">
          <h2>Antes de confiarle una compra</h2>
          <div>
            {faqs.map(([q, a]) => (
              <details key={q}>
                <summary>{q}<Plus aria-hidden="true" /></summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </section>

        <section className="block close">
          <h2>Probalo con tu próxima compra</h2>
          <p>Ya viene con tres presupuestos cargados. Cambialos por los tuyos y mirá quién gana.</p>
          <Actions />
        </section>
      </main>

      <footer>Deal Hunter Agent. Responde en español.</footer>
    </>
  );
}
