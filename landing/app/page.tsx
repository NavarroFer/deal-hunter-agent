import Link from "next/link";
import { Hero, Result } from "./components/hero";
import { AgentBand, Close, Faq, HowItWorks, Score } from "./components/sections";
import { repoUrl } from "../lib/data";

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

      <footer>
        <span>Deal Hunter Agent. Responde en español.</span>
        <a href={repoUrl} target="_blank" rel="noreferrer">Código en GitHub</a>
      </footer>
    </>
  );
}
