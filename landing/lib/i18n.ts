export type Locale = "es" | "en";

export const translator = (locale: Locale) => (es: string, en: string) => locale === "en" ? en : es;
export const numberLocale = (locale: Locale) => locale === "en" ? "en-US" : "es-AR";

export function sitePaths(locale: Locale) {
  return locale === "en" ? { home: "/en", try: "/en/probar", privacy: "/en/privacy", history: "/en/history" } : { home: "/", try: "/probar", privacy: "/privacidad", history: "/historial" };
}

export function daysLabel(days: number, locale: Locale) {
  return locale === "en" ? (days === 1 ? "1 day" : days+" days") : (days === 1 ? "1 día" : days+" días");
}
