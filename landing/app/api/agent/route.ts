import { randomBytes } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";

// The browser stays on one origin; the proxy sends the comparison to the agent.
const LOCAL = process.env.NODE_ENV === "development";
const AGENT = process.env.AGENT_API_URL ||
  (LOCAL ? "http://127.0.0.1:8788" : "https://deal-hunter-agent-api.vercel.app");
const COOKIE = "dh_session";
const TOKEN = /^[A-Za-z0-9_-]{22}$/;

export const maxDuration = 60;

const fail = (status: number, error: string) => NextResponse.json({ error }, { status });

type AgentPath = "/message" | "/api-comparison" | "/demo-comparison";

async function forward(path: AgentPath, options: RequestInit = {}) {
  try {
    const upstream = await fetch(new URL(path, AGENT), {
      ...options,
      cache: "no-store",
      signal: AbortSignal.timeout(LOCAL && path === "/api-comparison" ? 300_000 : 55_000),
    });
    const text = await upstream.text();
    JSON.parse(text);
    return new NextResponse(text, {
      status: upstream.status,
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
    });
  } catch {
    return fail(502, "El agente no respondió. Revisá que esté levantado y probá de nuevo.");
  }
}

export function GET() {
  return forward("/demo-comparison");
}

export async function POST(request: NextRequest) {
  // Requiring JSON forces a CORS preflight, so other sites cannot send orders.
  if (!request.headers.get("content-type")?.startsWith("application/json")) return fail(415, "Formato no admitido.");
  const body = await request.text();
  if (Buffer.byteLength(body, "utf8") > 4_000_000) return fail(413, "El pedido es demasiado grande (máximo 4 MB).");

  const stored = request.cookies.get(COOKIE)?.value;
  const session = stored && TOKEN.test(stored) ? stored : randomBytes(16).toString("base64url");
  const path = request.nextUrl.searchParams.get("mode") === "live" ? "/api-comparison" : "/message";
  const response = await forward(path, {
    method: "POST",
    headers: { "Content-Type": "application/json", Cookie: COOKIE + "=" + session },
    body,
  });
  response.cookies.set(COOKIE, session, {
    httpOnly: true, sameSite: "strict", secure: !LOCAL, path: "/", maxAge: 86400,
  });
  return response;
}
