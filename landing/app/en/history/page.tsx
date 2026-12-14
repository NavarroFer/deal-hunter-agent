import type { Metadata } from "next";
import { HistoryPage } from "../../HistoryPage";

export const metadata: Metadata = { title: "History | Deal Hunter", robots: { index: false } };

export default function Page() {
  return <HistoryPage locale="en" />;
}
