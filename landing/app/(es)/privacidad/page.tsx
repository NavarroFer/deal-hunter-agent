import type { Metadata } from "next";
import { PrivacyPage } from "../../PrivacyPage";

export const metadata: Metadata = { title: "Privacidad | Deal Hunter" };

export default function Page() {
  return <PrivacyPage locale="es" />;
}
