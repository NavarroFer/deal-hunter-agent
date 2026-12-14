"use client";

import type { SupabaseClient } from "@supabase/supabase-js";
import { useEffect, useState } from "react";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
const FAILED = "No pude entrar con Google. Probá de nuevo; comparar funciona igual sin cuenta.";

let client: Promise<SupabaseClient> | undefined;
function supabase() {
  client ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(url!, key!, { auth: { flowType: "pkce" } }),
  );
  return client;
}

// Optional sign-in: comparing never depends on it, and without both variables it is not shown.
export function Account() {
  // undefined: still unknown; "": signed out.
  const [email, setEmail] = useState<string>();
  const [error, setError] = useState("");

  useEffect(() => {
    if (!url || !key) return;
    if (new URLSearchParams(location.search).has("error")) setError(FAILED);
    let gone = false;
    let stop = () => {};
    supabase()
      .then(async (db) => {
        if (gone) return;
        const { data } = db.auth.onAuthStateChange((_event, session) => setEmail(session?.user.email ?? ""));
        stop = () => data.subscription.unsubscribe();
        if ((await db.auth.initialize()).error) setError(FAILED);
      })
      .catch(() => setError(FAILED));
    return () => {
      gone = true;
      stop();
    };
  }, []);

  async function signIn() {
    setError("");
    const db = await supabase();
    const { error } = await db.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: `${location.origin}/probar` },
    });
    if (error) setError(FAILED);
  }

  async function signOut() {
    setError("");
    const db = await supabase();
    const { error } = await db.auth.signOut({ scope: "local" });
    if (error) setError("No pude cerrar la sesión. Probá de nuevo.");
  }

  if (!url || !key || email === undefined) return null;

  return (
    <div className="account">
      {email ? (
        <>
          <p className="hint">Entraste como {email}</p>
          <button className="btn secondary small" type="button" onClick={signOut}>Salir</button>
        </>
      ) : (
        <>
          <button className="btn secondary small" type="button" onClick={signIn}>Entrar con Google</button>
          <p className="hint">Es opcional: podés comparar sin cuenta.</p>
        </>
      )}
      {error && <p className="note bad" role="alert">{error}</p>}
    </div>
  );
}
