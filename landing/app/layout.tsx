import type { Metadata, Viewport } from "next";
import { Manrope } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const manrope = Manrope({ subsets: ["latin"], variable: "--f-manrope" });

const title = "Deal Hunter: compará presupuestos y mandá la orden de compra";
const description =
  "Un agente que compara de 2 a 5 presupuestos, elige el mejor y envía la orden de compra cuando la confirmás.";

export const metadata: Metadata = {
  title,
  description,
  openGraph: { title, description, siteName: "Deal Hunter", locale: "es_AR", type: "website" },
  twitter: { card: "summary_large_image", title, description },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#ff5a1f" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es-AR" className={manrope.variable}>
      <body>{children}</body>
    </html>
  );
}
