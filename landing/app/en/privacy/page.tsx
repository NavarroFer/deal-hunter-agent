import type { Metadata } from "next";
import { PrivacyPage } from "../../PrivacyPage";

export const metadata: Metadata = { title: "Privacy | Deal Hunter" };

export default function Page() {
  return <PrivacyPage locale="en" />;
}
