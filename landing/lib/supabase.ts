import type { SupabaseClient } from "@supabase/supabase-js";
import { useEffect, useState } from "react";
import { sitePaths, type Locale } from "./i18n";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

// Accounts are optional: without both variables there is no sign-in and no history.
export const accounts = Boolean(url && key);

let client: Promise<SupabaseClient> | undefined;
export function supabase() {
  client ??= import("@supabase/supabase-js").then(({ createClient }) =>
    createClient(url!, key!, { auth: { flowType: "pkce" } }),
  );
  return client;
}

// undefined: still unknown (or no accounts); "": signed out; otherwise the email.
export function useEmail() {
  const [email, setEmail] = useState<string>();

  useEffect(() => {
    if (!accounts) return;
    let gone = false;
    let stop = () => {};
    supabase()
      .then((db) => {
        if (gone) return;
        const { data } = db.auth.onAuthStateChange((_event, session) => setEmail(session?.user.email ?? ""));
        stop = () => data.subscription.unsubscribe();
      })
      .catch(() => setEmail(""));
    return () => {
      gone = true;
      stop();
    };
  }, []);

  return email;
}

// Google sends the visitor back to /probar; `back` returns them to the page they started on.
export const RETURN_TO = "dh_volver";

export async function signInWithGoogle(locale: Locale, back?: string) {
  if (back) sessionStorage.setItem(RETURN_TO, back);
  const db = await supabase();
  return db.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: location.origin + sitePaths(locale).try },
  });
}
