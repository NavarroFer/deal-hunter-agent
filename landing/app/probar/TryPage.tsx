import { translator, type Locale } from "../../lib/i18n";
import { SiteHeader } from "../components/SiteHeader";
import { Footer } from "../components/sections";
import { ExamplePrompt } from "../components/ExamplePrompt";
import { Account } from "./Account";
import { TryAgent } from "./TryAgent";
import "./probar.css";

export function TryPage({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <>
      <SiteHeader locale={locale} page="try" />
      <main className="try">
        <h1>{t("Probalo con ", "Try it with ")}<span className="hook">{t("tus presupuestos", "your supplier quotes")}</span></h1>
        <p className="lede">{t("Es el agente real. Compara, elige y recién envía la orden si vos lo confirmás.", "Compare quotes, see which supplier comes out ahead, and email the purchase order when you confirm.")}</p>
        <ExamplePrompt locale={locale} />
        <Account locale={locale} />
        <TryAgent locale={locale} />
      </main>
      <Footer locale={locale} />
    </>
  );
}
