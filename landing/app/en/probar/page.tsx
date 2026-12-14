import type { Metadata } from "next";
import { TryPage } from "../../probar/TryPage";

export const metadata: Metadata = { title: "Try Deal Hunter" };

export default function Page() {
  return <TryPage locale="en" />;
}
