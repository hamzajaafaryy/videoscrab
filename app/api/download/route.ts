import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
const schema = z.object({ url: z.string().url().max(2048), format_id: z.string().min(1).max(80), title: z.string().max(300).optional() });
export async function POST(request: NextRequest) {
  let body: unknown;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid download request." }, { status: 400 }); }
  const parsed = schema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ error: "Invalid download request." }, { status: 400 });
  if (!process.env.VIDEO_API_URL) return NextResponse.json({ error: "Download service is not configured yet." }, { status: 503 });
  try {
    const upstream = await fetch(new URL("/api/download", process.env.VIDEO_API_URL), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(parsed.data),
      signal: AbortSignal.timeout(15_000), cache: "no-store"
    });
    const data = await upstream.json().catch(() => ({ error: "Invalid response from download service." }));
    return NextResponse.json(data, { status: upstream.status, headers: { "Cache-Control": "no-store" } });
  } catch { return NextResponse.json({ error: "Download service connection failed." }, { status: 502 }); }
}