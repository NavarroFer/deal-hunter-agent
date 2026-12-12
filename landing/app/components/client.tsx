"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { agentUrl, repoUrl } from "../../lib/data";

export function Actions() {
  return (
    <div className="actions">
      <Link className="btn primary go" href="/probar">
        Comparar mis presupuestos <ArrowRight aria-hidden="true" />
      </Link>
      <a className="btn secondary" href={agentUrl || repoUrl} target="_blank" rel="noreferrer">
        {agentUrl ? "Abrirlo en ASI:One" : "Ver el código"}
      </a>
    </div>
  );
}

export function ConfirmOrder() {
  const [done, setDone] = useState(false);
  return (
    <div className="confirm">
      <button className="btn confirm-btn" type="button" onClick={() => setDone(!done)}>
        {done ? "Deshacer" : "Confirmar orden (simulación)"}
      </button>
      <p role="status">
        {done
          ? "Simulación: no se envió nada. En el agente, acá sale el mail y recibís el ID de envío."
          : "Sin tu confirmación no se manda nada."}
      </p>
    </div>
  );
}
