"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { agentUrl, repoUrl, themes } from "../../lib/data";

const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function ThemeSwitcher() {
  const [theme, setTheme] = useState<string>("");

  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "panel"), []);

  function pick(id: string, event: React.MouseEvent) {
    const apply = () => {
      document.documentElement.dataset.theme = id;
      flushSync(() => setTheme(id));
    };
    // The new theme opens as a circle from the button that was pressed.
    if (document.startViewTransition && !still()) {
      const box = event.currentTarget.getBoundingClientRect();
      document.documentElement.style.setProperty("--vx", `${box.x + box.width / 2}px`);
      document.documentElement.style.setProperty("--vy", `${box.y + box.height / 2}px`);
      document.startViewTransition(apply);
    } else apply();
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
        <button key={t.id} type="button" aria-pressed={theme === t.id} onClick={(e) => pick(t.id, e)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Actions() {
  return (
    <div className="actions">
      <Link className="btn primary go" href="/probar">
        Probar el producto <ArrowRight aria-hidden="true" />
      </Link>
      <a className="btn secondary" href={agentUrl || repoUrl} target="_blank" rel="noreferrer">
        {agentUrl ? "Abrirlo en ASI:One" : "Ver el código"}
      </a>
    </div>
  );
}

export function ConfirmOrder({ label = "Confirmar orden", stamp }: { label?: string; stamp?: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="confirm" data-done={done}>
      {done && stamp ? <span className="stamp" aria-hidden="true">{stamp}</span> : null}
      <button className="btn confirm-btn" type="button" onClick={() => setDone(!done)}>
        {done ? "Deshacer" : `${label} (simulación)`}
      </button>
      <p role="status">
        {done
          ? "Simulación: no se envió nada. En el agente, acá sale el mail y recibís el ID de envío."
          : "Sin tu confirmación no se manda nada."}
      </p>
    </div>
  );
}
