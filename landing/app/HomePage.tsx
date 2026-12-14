import type { Locale } from "../lib/i18n";
import { SiteHeader } from "./components/SiteHeader";
import { Hero, Result } from "./components/hero";
import { AgentBand, Close, Faq, Footer, HowItWorks, Score } from "./components/sections";

export function HomePage({ locale }: { locale: Locale }) {
  return (
    <>
      <SiteHeader locale={locale} page="home" />

      <main id="inicio">
        <Hero locale={locale} />
        <Result locale={locale} />
        <HowItWorks locale={locale} />
        <Score locale={locale} />
        <Faq locale={locale} />
        <Close locale={locale} />
        <AgentBand locale={locale} />
      </main>

      <Footer locale={locale} />
    </>
  );
}
