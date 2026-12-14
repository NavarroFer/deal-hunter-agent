"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { sitePaths, translator, type Locale } from "../../lib/i18n";
import { dropPending, keepPending, save, toPayload, type Saved } from "../../lib/history";
import { signInWithGoogle, useEmail } from "../../lib/supabase";
import type { Ranking } from "./Results";

export function SaveStatus({ locale, data }: { locale: Locale; data: Ranking }) {
  const t = translator(locale);
  const email = useEmail();
  const [state, setState] = useState<Saved | "saving">("saving");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (email === undefined) return;
    if (!email) return keepPending(toPayload(data));
    let current = true;
    dropPending();
    setState("saving");
    save(toPayload(data)).then((result) => current && setState(result));
    return () => {
      current = false;
    };
  }, [data, email, attempt]);

  if (email === undefined) return null;

  if (!email) {
    return (
      <div className="account" role="status">
        <p className="hint">{t("¿Querés guardar esta comparación y ver cómo cambian los precios?", "Want to keep this comparison and track how prices change?")}</p>
        <button className="btn secondary small" type="button" onClick={() => signInWithGoogle(locale)}>
          {t("Guardarla con Google", "Save it with Google")}
        </button>
      </div>
    );
  }

  return (
    <div className="account" role="status">
      <p className="hint">
        {state === "saving" && t("Guardando en tu historial…", "Saving to your history…")}
        {state === "saved" && t("Guardada en tu historial.", "Saved to your history.")}
        {state === "already" && t("Ya estaba en tu historial.", "Already in your history.")}
        {state === "error" && t("No pude guardarla en tu historial.", "Could not save it to your history.")}
      </p>
      {state === "error" && (
        <button className="btn secondary small" type="button" onClick={() => setAttempt(attempt + 1)}>{t("Reintentar", "Try again")}</button>
      )}
      {(state === "saved" || state === "already") && <Link href={sitePaths(locale).history}>{t("Ver historial", "View history")}</Link>}
    </div>
  );
}
