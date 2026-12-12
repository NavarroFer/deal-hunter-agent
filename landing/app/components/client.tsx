"use client";

import { useEffect, useState } from "react";
import { agentUrl, examplePrompt, repoUrl, themes } from "../../lib/data";

export function ThemeSwitcher() {
  const [theme, setTheme] = useState<string>("");

  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "panel"), []);

  function pick(id: string) {
    document.documentElement.dataset.theme = id;
    setTheme(id);
    const url = new URL(window.location.href);
    url.searchParams.set("tema", id);
    window.history.replaceState(null, "", url);
    try {
      localStorage.setItem("tema", id);
    } catch {
      // Private mode: the URL still carries the choice.
    }
  }

  return (
    <div className="switcher" role="group" aria-label="Cambiar de tema">
      <span aria-hidden="true">Tema</span>
      {themes.map((t) => (
        <button key={t.id} type="button" aria-pressed={theme === t.id} onClick={() => pick(t.id)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Actions() {
  const [copied, setCopied] = useState<"" | "ok" | "error">("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(examplePrompt);
      setCopied("ok");
    } catch {
      setCopied("error");
    }
  }

  return (
    <div className="actions">
      <a className="btn primary" href={agentUrl || repoUrl} target="_blank" rel="noreferrer">
        {agentUrl ? "Probar en ASI:One" : "Ver el código en GitHub"}
      </a>
      <button className="btn secondary" type="button" onClick={copy}>
        {copied === "ok" ? "Ejemplo copiado" : "Copiar el mensaje de ejemplo"}
      </button>
      <p className="actions-status" role="status">
        {copied === "error" ? "No pude copiar. El ejemplo completo está en el README del repo." : ""}
      </p>
    </div>
  );
}

export function ConfirmOrder({ label = "Confirmar orden", stamp }: { label?: string; stamp?: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="confirm" data-done={done}>
      {done && stamp ? <span className="stamp" aria-hidden="true">{stamp}</span> : null}
      <button className="btn confirm-btn" type="button" onClick={() => setDone(!done)}>
        {done ? "Deshacer" : label}
      </button>
      <p role="status">
        {done
          ? "Simulación: no se envió nada. En el agente, acá sale el mail y recibís el ID de envío."
          : "Sin tu confirmación no se manda nada."}
      </p>
    </div>
  );
}
