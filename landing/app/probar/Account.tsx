"use client";

import type { SupabaseClient } from "@supabase/supabase-js";
import { useEffect, useState } from "react";
import { sitePaths, translator, type Locale } from "../../lib/i18n";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

let client: Promise<SupabaseClient> | undefined;
function supabase() {
  client ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(url!, key!, { auth: { flowType: "pkce" } }),
  );
  return client;
}

// Optional sign-in: comparing never depends on it, and without both variables it is not shown.
export function Account({ locale }: { locale: Locale }) {
  const t = translator(locale);
  const failed = t("No pude entrar con Google. Probá de nuevo; comparar funciona igual sin cuenta.",
    "Could not sign in with Google. Try again; you can still compare without an account.");
  // undefined: still unknown; "": signed out.
  const [email, setEmail] = useState<string>();
  const [error, setError] = useState("");

  useEffect(() => {
    if (!url || !key) return;
    if (new URLSearchParams(location.search).has("error")) setError(failed);
    let gone = false;
    let stop = () => {};
    supabase()
      .then(async (db) => {
        if (gone) return;
        const { data } = db.auth.onAuthStateChange((_event, session) => setEmail(session?.user.email ?? ""));
        stop = () => data.subscription.unsubscribe();
        if ((await db.auth.initialize()).error) setError(failed);
      })
      .catch(() => setError(failed));
    return () => {
      gone = true;
      stop();
    };
  }, [failed]);

  async function signIn() {
    setError("");
    const db = await supabase();
    const { error } = await db.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: location.origin + sitePaths(locale).try },
    });
    if (error) setError(failed);
  }

  async function signOut() {
    setError("");
    const db = await supabase();
    const { error } = await db.auth.signOut({ scope: "local" });
    if (error) setError(t("No pude cerrar la sesión. Probá de nuevo.", "Could not sign out. Try again."));
  }

  if (!url || !key || email === undefined) return null;

  return (
    <div className="account">
      {email ? (
        <>
          <p className="hint">{t("Entraste como ", "Signed in as ")}{email}</p>
          <button className="btn secondary small" type="button" onClick={signOut}>{t("Salir", "Sign out")}</button>
        </>
      ) : (
        <>
          <button className="btn secondary small" type="button" onClick={signIn}>{t("Entrar con Google", "Sign in with Google")}</button>
          <p className="hint">{t("Es opcional: podés comparar sin cuenta.", "Optional: you can compare without an account.")}</p>
        </>
      )}
      {error && <p className="note bad" role="alert">{error}</p>}
    </div>
  );
}
