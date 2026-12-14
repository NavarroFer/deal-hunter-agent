import type { Metadata } from "next";
import Link from "next/link";
import { Footer } from "../components/sections";

export const metadata: Metadata = { title: "Privacidad | Deal Hunter" };

export default function Page() {
  return (
    <>
      <header className="top">
        <Link className="brand" href="/">Deal Hunter</Link>
        <Link className="btn secondary small" href="/">Volver al inicio</Link>
      </header>
      <main className="legal">
        <h1>Privacidad</h1>
        <p>Qué pasa con tus datos cuando usás Deal Hunter. Última actualización: 14 de diciembre de 2026.</p>

        <h2>Los presupuestos</h2>
        <p>
          Lo que subís o escribís se envía al agente para compararlo. Para leerlo usamos OpenAI o Nebius
          (modelos de lenguaje) y LlamaParse (PDF). La cotización de monedas se consulta a ExchangeRate-API.
        </p>
        <p>
          No tenemos un archivo de tus presupuestos. La orden pendiente queda en memoria hasta 30 minutos.
          Los servicios que nombramos tratan lo que reciben según sus propias políticas.
        </p>

        <h2>La orden de compra</h2>
        <p>Si la confirmás y el envío está autorizado, la orden sale por mail a través de Resend.</p>

        <h2>La cuenta de Google (opcional)</h2>
        <p>
          Podés comparar sin cuenta. Si entrás con Google, guardamos en Supabase tu nombre, tu email y los datos
          de perfil que Google comparte, para registrarte como usuario de la app. No pedimos acceso a tu Gmail,
          tu Drive ni tus contactos. La sesión queda guardada en tu navegador hasta que tocás «Salir».
        </p>

        <h2>Cookies y medición</h2>
        <p>
          Usamos una cookie propia, que dura un día, para saber de quién es cada orden pendiente. Si le escribís
          al agente desde ASI:One, enviamos a Merry Shipmas un identificador cifrado para contar usuarios, sin el
          contenido del mensaje. La web está alojada en Vercel.
        </p>

        <h2>Borrar tus datos o consultar</h2>
        <p>
          Abrí un pedido en <a href="https://github.com/NavarroFer/deal-hunter-agent/issues">GitHub</a> y te
          respondemos ahí. Es público: no pongas ahí tu email ni otros datos personales.
        </p>
      </main>
      <Footer />
    </>
  );
}
