import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Página no encontrada · Deal Hunter" };

export default function NotFound() {
  return (
    <>
      <header className="top">
        <Link className="brand" href="/">Deal Hunter</Link>
      </header>
      <main className="try">
        <h1>Esa página no existe</h1>
        <p className="lede">El enlace está mal escrito o la página se movió.</p>
        <div className="actions">
          <Link className="btn primary" href="/probar">Probar el producto</Link>
          <Link className="btn secondary" href="/">Volver al inicio</Link>
        </div>
      </main>
    </>
  );
}
