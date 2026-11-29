import { NextRequest, NextResponse } from "next/server";

export const runtime = "nodejs";
export const maxDuration = 300;
type Context = { params: Promise<{ ticketId: string }> };

export async function GET(_request: NextRequest, context: Context) {
  const { ticketId } = await context.params;
  if (!/^[A-Za-z0-9_-]{30,100}$/.test(ticketId)) {
    return NextResponse.json({ error: "Invalid download ticket." }, { status: 400 });
  }
  const api = process.env.VIDEO_API_URL;
  const token = process.env.VIDEO_API_TOKEN;
  if (!api || !token) return NextResponse.json({ error: "Download service is not configured." }, { status: 503 });
  try {
    const upstream = await fetch(`${api.replace(/\/$/, "")}/api/file/${ticketId}`, {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store", signal: AbortSignal.timeout(300_000),
    });
    if (!upstream.ok) {
      const data = await upstream.json().catch(() => ({ error: "Download ticket expired or unavailable." }));
      return NextResponse.json(data, { status: upstream.status, headers: { "Cache-Control": "no-store" } });
    }
    const headers = new Headers();
    for (const key of ["content-type", "content-length", "content-disposition"]) {
      const value = upstream.headers.get(key);
      if (value) headers.set(key, value);
    }
    headers.set("Cache-Control", "no-store");
    headers.set("X-Content-Type-Options", "nosniff");
    return new NextResponse(upstream.body, { status: 200, headers });
  } catch {
    return NextResponse.json({ error: "The file transfer failed or timed out." }, { status: 502 });
  }
}
