import { translator, type Locale } from "../lib/i18n";
import { SiteHeader } from "./components/SiteHeader";
import { Footer } from "./components/sections";
import { History } from "./History";

export function HistoryPage({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <>
      <SiteHeader locale={locale} page="history" />
      <main className="past">
        <h1>{t("Mi historial", "My history")}</h1>
        <History locale={locale} />
      </main>
      <Footer locale={locale} />
    </>
  );
}
