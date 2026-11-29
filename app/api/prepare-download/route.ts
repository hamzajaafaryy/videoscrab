import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";

export const runtime = "nodejs";
export const maxDuration = 300;
const schema = z.object({ url: z.string().url().max(2048), format_id: z.string().min(1).max(100).regex(/^[A-Za-z0-9:._+-]+$/) });

export async function POST(request: NextRequest) {
  let body: unknown;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid download request." }, { status: 400 }); }
  const parsed = schema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ error: "Invalid download request." }, { status: 400 });
  const source = new URL(parsed.data.url);
  if (!["http:", "https:"].includes(source.protocol) || source.username || source.password) {
    return NextResponse.json({ error: "Only public HTTP and HTTPS links are supported." }, { status: 400 });
  }
  const api = process.env.VIDEO_API_URL;
  const token = process.env.VIDEO_API_TOKEN;
  if (!api || !token) return NextResponse.json({ error: "Download service is not configured yet." }, { status: 503 });
  try {
    const upstream = await fetch(`${api.replace(/\/$/, "")}/api/prepare-download`, {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(parsed.data), signal: AbortSignal.timeout(300_000), cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ error: "Invalid response from download service." }));
    return NextResponse.json(data, { status: upstream.status, headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ error: "Download service connection failed or timed out." }, { status: 502 });
  }
}
