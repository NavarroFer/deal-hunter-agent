import { translator, type Locale } from "../lib/i18n";
import { SiteHeader } from "./components/SiteHeader";
import { Footer } from "./components/sections";

export function PrivacyPage({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const sections = [
    [t("Los presupuestos", "Supplier quotes"),
      t("Lo que subís o escribís se envía al agente para compararlo. Para leerlo usamos OpenAI o Nebius (modelos de lenguaje) y LlamaParse (PDF e imágenes PNG). La cotización de monedas se consulta a ExchangeRate-API.",
        "What you upload or type is sent to the agent to be compared. To read it we use OpenAI or Nebius (language models) and LlamaParse (PDFs and PNG images). Exchange rates come from ExchangeRate-API."),
      t("Si comparás sin cuenta, no guardamos tus presupuestos. Lo que vas mandando en el chat guiado y la orden pendiente quedan en memoria hasta 30 minutos. Los servicios que nombramos tratan lo que reciben según sus propias políticas.",
        "If you compare without an account, we do not store your quotes. What you send in the guided chat and a pending order stay in memory for up to 30 minutes. The services named here handle what they receive under their own policies.")],
    [t("Tu historial", "Your history"),
      t("Con la sesión abierta, guardamos en Supabase el resultado de cada comparación: lo que pediste, proveedores, totales, plazos, condiciones de pago, precios por artículo y puntaje, para mostrarte cómo cambian. No guardamos los archivos. Solo vos ves tu historial desde la app, y podés borrar cada comparación desde «Mi historial».",
        "While signed in, we store the result of each comparison in Supabase: what you asked for, suppliers, totals, delivery times, payment terms, unit prices and scores, to show you how they change. We do not store the files. Only you can see your history in the app, and you can delete any comparison from “My history”.")],
    [t("La orden de compra", "Purchase orders"),
      t("Si la confirmás y el envío está autorizado, la orden sale por mail a través de Resend.",
        "If you confirm it and sending is authorized, the order is emailed through Resend.")],
    [t("La cuenta de Google (opcional)", "Google account (optional)"),
      t("Podés comparar sin cuenta. Si entrás con Google, guardamos en Supabase tu nombre, tu email y los datos de perfil que Google comparte, para registrarte como usuario de la app. No pedimos acceso a tu Gmail, tu Drive ni tus contactos. La sesión queda guardada en tu navegador hasta que tocás «Salir».",
        "You can compare without an account. If you sign in with Google, we store your name, email and the profile details Google shares in Supabase, to register you as a user of the app. We do not ask for access to your Gmail, Drive or contacts. The session stays in your browser until you choose “Sign out”.")],
    [t("Cookies y medición", "Cookies and measurement"),
      t("Usamos una cookie propia, que dura un día, para saber de quién es cada orden pendiente. Si le escribís al agente desde ASI:One, enviamos a Merry Shipmas un identificador cifrado para contar usuarios, sin el contenido del mensaje. En el servidor del agente guardamos además un código cifrado por persona, sin tu dirección ni tus mensajes, para saber cuántas lo usaron. Cuando visitás la web, el contador de Merry Shipmas guarda un identificador aleatorio en tu navegador. Usa almacenamiento local y, si no está disponible, almacenamiento de sesión o memoria. Envía ese identificador, el del proyecto y el canal web. Si abrís un enlace con tester_tag, también envía esa etiqueta. El contador no lee tu email, los formularios ni tus presupuestos. Merry Shipmas registra un hash con sal del identificador, el proyecto, el canal y la fecha y hora UTC. Conserva el hash hasta el 23 de marzo de 2027. La web está alojada en Vercel.",
        "We use our own cookie, which lasts one day, to know whose pending order is whose. If you message the agent from ASI:One, we send Merry Shipmas a hashed identifier to count users, without the message content. The agent server also keeps a hashed code per person, without your address or messages, to know how many people used it. When you visit the site, the Merry Shipmas counter stores a random identifier in your browser. It uses local storage, falling back to session storage or memory. It sends that identifier, the project ID and the web channel. If you open a link with a tester_tag, it also sends that tag. The counter does not read your email, forms or quotes. Merry Shipmas logs a salted hash of the identifier, the project, the channel and the UTC timestamp. It keeps the hash until March 23, 2027. The site is hosted on Vercel.")],
  ];

  return (
    <>
      <SiteHeader locale={locale} page="privacy" />
      <main className="legal">
        <h1>{t("Privacidad", "Privacy")}</h1>
        <p>{t("Qué pasa con tus datos cuando usás Deal Hunter. Última actualización: 19 de diciembre de 2026.",
          "What happens to your data when you use Deal Hunter. Last updated: December 19, 2026.")}</p>
        {sections.map(([title, ...paragraphs]) => (
          <section key={title}>
            <h2>{title}</h2>
            {paragraphs.map((text) => <p key={text}>{text}</p>)}
          </section>
        ))}
        <h2>{t("Borrar tus datos o consultar", "Delete your data or ask a question")}</h2>
        <p>
          {t("Abrí un pedido en ", "Open an issue on ")}
          <a href="https://github.com/NavarroFer/deal-hunter-agent/issues">GitHub</a>
          {t(" y te respondemos ahí. Es público: no pongas tu email ni otros datos personales.",
            " and we will reply there. It is public: do not include your email or other personal data.")}
        </p>
      </main>
      <Footer locale={locale} />
    </>
  );
}
