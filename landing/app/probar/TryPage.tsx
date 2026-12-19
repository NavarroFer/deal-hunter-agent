import { translator, type Locale } from "../../lib/i18n";
import { SiteHeader } from "../components/SiteHeader";
import { Footer } from "../components/sections";
import { Account } from "./Account";
import { TryAgent } from "./TryAgent";
import "./probar.css";

export function TryPage({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <>
      <SiteHeader locale={locale} page="try" />
      <main className="try">
        <h1>{t("Te pregunto. ", "I ask. ")}<span className="hook">{t("Después comparo.", "Then I compare.")}</span></h1>
        <p className="lede">{t("Una pregunta por vez. Si no tenés presupuestos, armo tres de prueba y te muestro quién conviene.", "One question at a time. If you have no quotes yet, I build three samples and show who comes out ahead.")}</p>
        <Account locale={locale} />
        <TryAgent locale={locale} />
      </main>
      <Footer locale={locale} />
    </>
  );
}
