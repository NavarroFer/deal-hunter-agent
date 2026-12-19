"use client";

import { translator, type Locale } from "../../lib/i18n";
import { useState } from "react";
import { examplePrompt } from "../../lib/data";

export function ExamplePrompt({ locale, tone = "plain" }: { locale: Locale; tone?: "plain" | "band" }) {
  const t = translator(locale);
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(examplePrompt);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className={tone === "band" ? "example-prompt band" : "example-prompt"}>
      <p>{t("Para probar el agente en ASI:One, pegá este mensaje:", "To try the agent in ASI:One, paste this message:")}</p>
      <pre>{examplePrompt}</pre>
      <button className={tone === "band" ? "btn light small" : "btn secondary small"} type="button" onClick={() => void copy()}>
        {copied ? t("Copiado", "Copied") : t("Copiar el ejemplo", "Copy the example")}
      </button>
    </div>
  );
}
