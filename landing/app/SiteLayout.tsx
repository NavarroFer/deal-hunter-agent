import type { Metadata, Viewport } from "next";
import { Manrope } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";
import { translator, type Locale } from "../lib/i18n";

const manrope = Manrope({ subsets: ["latin"], variable: "--f-manrope" });

export function siteMetadata(locale: Locale): Metadata {
  const t = translator(locale);
  const title = t("Deal Hunter: compará presupuestos y mandá la orden de compra",
    "Deal Hunter: compare supplier quotes and send purchase orders");
  const description = t(
    "Un agente que compara de 2 a 5 presupuestos, elige el mejor y envía la orden de compra cuando la confirmás.",
    "Compare two to five supplier quotes. See which is the best fit and send a purchase order when you approve it.",
  );
  return {
    title,
    description,
    openGraph: { title, description, siteName: "Deal Hunter", locale: t("es_AR", "en_US"), type: "website" },
    twitter: { card: "summary_large_image", title, description },
  };
}

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#ff5a1f" };

export function SiteLayout({ children, locale }: { children: ReactNode; locale: Locale }) {
  return (
    <html lang={locale === "en" ? "en" : "es-AR"} className={manrope.variable}>
      <head>
        <script defer src="https://app.merryshipmas.com/u.js" data-project="deal-hunter-agent"></script>
      </head>
      <body>{children}</body>
    </html>
  );
}
