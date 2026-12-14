"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { sitePaths, translator, type Locale } from "../../lib/i18n";
import { savePending, type Saved } from "../../lib/history";
import { accounts, RETURN_TO, signInWithGoogle, supabase, useEmail } from "../../lib/supabase";

// Optional sign-in: comparing never depends on it, and without both variables it is not shown.
export function Account({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const failed = t("No pude entrar con Google. Probá de nuevo; comparar funciona igual sin cuenta.",
    "Could not sign in with Google. Try again; you can still compare without an account.");
  const email = useEmail();
  const [error, setError] = useState("");
  const [restored, setRestored] = useState<Saved | null>(null);

  useEffect(() => {
    if (!accounts) return;
    if (new URLSearchParams(location.search).has("error")) setError(failed);
    supabase()
      .then(async (db) => {
        if ((await db.auth.initialize()).error) setError(failed);
      })
      .catch(() => setError(failed));
  }, [failed]);

  // Back from Google: keep what was compared before signing in, and go where the visitor was.
  useEffect(() => {
    if (!email) return;
    savePending().then((result) => {
      setRestored(result);
      const back = sessionStorage.getItem(RETURN_TO);
      sessionStorage.removeItem(RETURN_TO);
      if (back === sitePaths(locale).history) location.replace(back);
    });
  }, [email, locale]);

  async function signIn() {
    setError("");
    const { error } = await signInWithGoogle(locale);
    if (error) setError(failed);
  }

  async function signOut() {
    setError("");
    const db = await supabase();
    const { error } = await db.auth.signOut({ scope: "local" });
    if (error) setError(t("No pude cerrar la sesión. Probá de nuevo.", "Could not sign out. Try again."));
  }

  if (email === undefined) return null;

  return (
    <div className="account">
      {email ? (
        <>
          <p className="hint">{t("Entraste como ", "Signed in as ")}{email}</p>
          <Link className="btn secondary small" href={sitePaths(locale).history}>{t("Mi historial", "My history")}</Link>
          <button className="btn secondary small" type="button" onClick={signOut}>{t("Salir", "Sign out")}</button>
        </>
      ) : (
        <>
          <button className="btn secondary small" type="button" onClick={signIn}>{t("Entrar con Google", "Sign in with Google")}</button>
          <p className="hint">{t("Es opcional: podés comparar sin cuenta.", "Optional: you can compare without an account.")}</p>
        </>
      )}
      {restored === "saved" && <p className="hint" role="status">{t("Guardé tu última comparación en el historial.", "Your last comparison is now in your history.")}</p>}
      {error && <p className="note bad" role="alert">{error}</p>}
    </div>
  );
}
