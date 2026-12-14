import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "../components/sections";
import { Account } from "./Account";
import { TryAgent } from "./TryAgent";
import "./probar.css";

export const metadata: Metadata = { title: "Probar Deal Hunter" };

export default function Page() {
  return (
    <>
      <header className="top">
        <Link className="brand" href="/">Deal Hunter</Link>
        <nav aria-label="Secciones">
          <Link href="/#como">Cómo funciona</Link>
          <Link href="/#puntaje">Cómo elige</Link>
          <Link href="/#preguntas">Preguntas</Link>
        </nav>
        <Link className="btn secondary small" href="/">Volver al inicio</Link>
      </header>
      <main className="try">
        <h1>Probalo con <span className="hook">tus presupuestos</span></h1>
        <p className="lede">Es el agente real. Compara, elige y recién envía la orden si vos lo confirmás.</p>
        <Account />
        <TryAgent />
      </main>
      <Footer />
    </>
  );
}
