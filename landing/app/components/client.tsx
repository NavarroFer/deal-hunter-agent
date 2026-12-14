"use client";

import { sitePaths, translator, type Locale } from "../../lib/i18n";
import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { agentUrl, repoUrl } from "../../lib/data";

export function Actions({ locale }: { locale: Locale }) {
  const t = translator(locale);
  return (
    <div className="actions">
      <Link className="btn primary go" href={sitePaths(locale).try}>
        {t("Comparar mis presupuestos", "Compare my quotes")} <ArrowRight aria-hidden="true" />
      </Link>
      <a className="btn secondary" href={agentUrl || repoUrl} target="_blank" rel="noreferrer">
        {agentUrl ? t("Abrirlo en ASI:One", "Open in ASI:One") : t("Ver el código", "View source code")}
      </a>
    </div>
  );
}

export function ConfirmOrder({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const [done, setDone] = useState(false);
  return (
    <div className="confirm">
      <button className="btn confirm-btn" type="button" onClick={() => setDone(!done)}>
        {done ? t("Deshacer", "Undo") : t("Confirmar orden (simulación)", "Confirm order (simulation)")}
      </button>
      <p role="status">
        {done
          ? t("Simulación: no se envió nada. En el agente, acá sale el mail y recibís el ID de envío.", "Simulation: no email was sent. In the live flow, you’ll get a delivery ID.")
          : t("Sin tu confirmación no se manda nada.", "You approve the order before it goes out.")}
      </p>
    </div>
  );
}
