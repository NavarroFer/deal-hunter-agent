import type { Metadata, Viewport } from "next";
import { Archivo, Courier_Prime, League_Gothic, Libre_Franklin, Manrope, Saira, Saira_Extra_Condensed } from "next/font/google";
import type { ReactNode } from "react";
import { ThemeSwitcher } from "./components/client";
import "./globals.css";

const manrope = Manrope({ subsets: ["latin"], variable: "--f-manrope" });
// Only the default theme preloads; the others download when their theme is shown.
const saira = Saira({ subsets: ["latin"], variable: "--f-saira", preload: false });
const sairaTight = Saira_Extra_Condensed({ subsets: ["latin"], weight: ["700", "900"], variable: "--f-saira-tight", preload: false });
const courier = Courier_Prime({ subsets: ["latin"], weight: ["400", "700"], variable: "--f-courier", preload: false });
const franklin = Libre_Franklin({ subsets: ["latin"], variable: "--f-franklin", preload: false });
const gothic = League_Gothic({ subsets: ["latin"], variable: "--f-gothic", preload: false });
const archivo = Archivo({ subsets: ["latin"], variable: "--f-archivo", preload: false });

export const metadata: Metadata = {
  title: "Deal Hunter: compará presupuestos y mandá la orden de compra",
  description: "Un agente que compara de 2 a 5 presupuestos, elige el mejor y envía la orden de compra cuando la confirmás.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

// Runs before paint so a shared ?tema= link never flashes the default theme.
const pickTheme = `try{var i=["panel","tabla","talonario","afiche"],t=new URLSearchParams(location.search).get("tema")||localStorage.getItem("tema");if(i.indexOf(t)>-1)document.documentElement.dataset.theme=t}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  const fonts = [manrope, saira, sairaTight, courier, franklin, gothic, archivo].map((f) => f.variable).join(" ");
  return (
    <html lang="es-AR" data-theme="panel" className={fonts} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: pickTheme }} />
      </head>
      <body>
        {children}
        <ThemeSwitcher />
      </body>
    </html>
  );
}
