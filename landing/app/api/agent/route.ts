import { randomBytes } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";

// Forwards /probar to the deployed agent, so the browser stays on one origin.
const AGENT = process.env.AGENT_API_URL || "https://deal-hunter-agent-api.vercel.app";
const COOKIE = "dh_session";
const TOKEN = /^[A-Za-z0-9_-]{22}$/;

// Reading PDFs can take a while.
export const maxDuration = 60;

const fail = (status: number, error: string) => NextResponse.json({ error }, { status });

export async function POST(request: NextRequest) {
  // Requiring JSON forces a CORS preflight, so other sites cannot post here.
  if (!request.headers.get("content-type")?.startsWith("application/json")) return fail(415, "Formato no admitido.");
  const body = await request.text();
  if (body.length > 4_000_000) return fail(413, "El pedido es demasiado grande (máximo 4 MB).");

  // The agent ties a pending order to this id, so it has to survive between turns.
  const stored = request.cookies.get(COOKIE)?.value;
  const session = stored && TOKEN.test(stored) ? stored : randomBytes(16).toString("base64url");

  let status: number;
  let text: string;
  try {
    const upstream = await fetch(new URL("/message", AGENT), {
      method: "POST",
      headers: { "Content-Type": "application/json", Cookie: `${COOKIE}=${session}` },
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(55_000),
    });
    status = upstream.status;
    text = await upstream.text();
    JSON.parse(text);
  } catch {
    return fail(502, "El agente no respondió. Probá de nuevo en unos segundos.");
  }

  const response = new NextResponse(text, {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
  response.cookies.set(COOKIE, session, {
    httpOnly: true, sameSite: "strict", secure: process.env.NODE_ENV === "production", path: "/", maxAge: 86400,
  });
  return response;
}
