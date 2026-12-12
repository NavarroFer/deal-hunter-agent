import { ImageResponse } from "next/og";
import { ars, pts, quotes } from "../lib/data";

export const alt = "Deal Hunter: compará presupuestos y mandá la orden de compra";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// The preview shown when the link is shared (WhatsApp, Slack and so on).
export default function Preview() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", background: "#f4f4f5", color: "#18181b", position: "relative" }}>
        <div style={{ position: "absolute", left: -100, top: 400, width: 1400, height: 400, background: "#ff5a1f", transform: "skewY(-6deg)", display: "flex" }} />
        <div style={{ marginTop: 56, fontSize: 30, color: "#c2410c", display: "flex" }}>Deal Hunter</div>
        <div style={{ marginTop: 12, fontSize: 64, lineHeight: 1.1, textAlign: "center", maxWidth: 1000, display: "flex", justifyContent: "center" }}>
          Compará presupuestos y mandá la orden de compra
        </div>
        <div style={{ marginTop: 40, width: 900, display: "flex", flexDirection: "column", background: "#fff", borderRadius: 24, padding: 20, boxShadow: "0 24px 50px -20px rgba(24,24,27,.35)" }}>
          {quotes.map((q, i) => (
            <div key={q.name} style={{ display: "flex", justifyContent: "space-between", padding: "16px 24px", borderRadius: 14, fontSize: 30, background: i === 0 ? "#ffe8dd" : "#fff" }}>
              <div style={{ display: "flex", width: 380 }}>{q.name}</div>
              <div style={{ display: "flex" }}>{ars(q.total)}</div>
              <div style={{ display: "flex", width: 200, justifyContent: "flex-end" }}>{pts(q.score)} puntos</div>
            </div>
          ))}
        </div>
      </div>
    ),
    size,
  );
}
