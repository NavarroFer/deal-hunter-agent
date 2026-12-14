import { House } from "lucide-react";
import Link from "next/link";
import { sitePaths, translator, type Locale } from "../../lib/i18n";

export function SiteHeader({ locale, page }: { locale: Locale; page: "home" | "try" | "privacy" | "history" }) {
  const t = translator(locale);
  const paths = sitePaths(locale);
  const other = locale === "en" ? "es" : "en";
  const alternate = sitePaths(other)[page];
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
        <Link className="btn secondary small lang-switch" href={alternate} hrefLang={other} lang={other}
          aria-label={t("English", "Español")}>
          <span className="lang-long">{t("English", "Español")}</span>
          <span className="lang-short">{t("EN", "ES")}</span>
        </Link>
        {page === "home" ? (
          <Link className="btn primary small" href={paths.try}>{t("Probar", "Try it")}</Link>
        ) : (
          <Link className="btn secondary small home-btn" href={paths.home}
            aria-label={t("Volver al inicio", "Back to home")} title={t("Volver al inicio", "Back to home")}>
            <House aria-hidden="true" />
          </Link>
        )}
      </div>
    </header>
  );
}
