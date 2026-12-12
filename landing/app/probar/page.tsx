import type { Metadata } from "next";
import Link from "next/link";
import { TryAgent } from "./TryAgent";

export const metadata: Metadata = { title: "Probar Deal Hunter" };

export default function Page() {
  return (
    <>
      <header className="top">
        <Link className="brand" href="/">Deal Hunter</Link>
        <Link className="back" href="/">Volver al inicio</Link>
      </header>
      <main className="try">
        <h1>Probalo con tus presupuestos</h1>
        <p className="lede">Es el agente real. Compara, elige y recién envía la orden si vos lo confirmás.</p>
        <TryAgent />
      </main>
    </>
  );
}
