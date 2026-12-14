import Link from "next/link";
import { sitePaths, translator, type Locale } from "../../lib/i18n";

export function SiteHeader({ locale, page }: { locale: Locale; page: "home" | "try" | "privacy" }) {
  const t = translator(locale);
  const paths = sitePaths(locale);
  const alternate = sitePaths(locale === "en" ? "es" : "en")[page];
  const section = (id: string) => page === "home" ? "#"+id : paths.home+"#"+id;

  return (
    <header className="top">
      <Link className="brand" href={paths.home}>Deal Hunter</Link>
      <nav aria-label={t("Secciones", "Sections")}>
        <Link href={section("como")}>{t("Cómo funciona", "How it works")}</Link>
        <Link href={section("puntaje")}>{t("Cómo elige", "Scoring")}</Link>
        <Link href={section("preguntas")}>{t("Preguntas", "FAQ")}</Link>
      </nav>
      <div className="top-actions">
        <Link className="btn secondary small lang-switch" href={alternate}
          hrefLang={locale === "en" ? "es" : "en"} lang={locale === "en" ? "es" : "en"}>
          {t("English", "Español")}
        </Link>
        <Link className={page === "home" ? "btn primary small" : "btn secondary small"}
          href={page === "home" ? paths.try : paths.home}>
          {page === "home" ? t("Probar", "Try it") : t("Volver al inicio", "Back to home")}
        </Link>
      </div>
    </header>
  );
}
