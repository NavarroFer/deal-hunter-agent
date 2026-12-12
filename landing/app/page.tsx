import Link from "next/link";
import { Hero, Result } from "./components/hero";
import { AgentBand, Close, Faq, Footer, HowItWorks, Score } from "./components/sections";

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
        <Hero />
        <Result />
        <HowItWorks />
        <Score />
        <Faq />
        <Close />
        <AgentBand />
      </main>

      <Footer />
    </>
  );
}
