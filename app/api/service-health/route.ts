import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const api = process.env.VIDEO_API_URL;
  if (!api) {
    return NextResponse.json(
      { status: "unavailable", reason: "Backend service binding is missing." },
      { status: 503, headers: { "Cache-Control": "no-store" } },
    );
  }

  try {
    const response = await fetch(`${api.replace(/\/$/, "")}/api/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    const data = await response.json().catch(() => ({ status: "invalid-response" }));
    return NextResponse.json(data, {
      status: response.status,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json(
      { status: "unavailable", reason: "Backend health check failed." },
      { status: 502, headers: { "Cache-Control": "no-store" } },
    );
  }
}
