import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";

export const runtime = "nodejs";
export const maxDuration = 60;
const schema = z.object({ url: z.string().url().max(2048) });

export async function POST(request: NextRequest) {
  let body: unknown;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Please enter a valid video URL." }, { status: 400 }); }
  const parsed = schema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ error: "Please enter a valid video URL." }, { status: 400 });
  const source = new URL(parsed.data.url);
  if (!["http:", "https:"].includes(source.protocol) || source.username || source.password) {
    return NextResponse.json({ error: "Only public HTTP and HTTPS links are supported." }, { status: 400 });
  }
  const api = process.env.VIDEO_API_URL;
  const token = process.env.VIDEO_API_TOKEN;
  if (!api || !token) return NextResponse.json({ error: "Video analysis service is not configured yet. Please try again later." }, { status: 503 });
  try {
    const upstream = await fetch(`${api.replace(/\/$/, "")}/api/analyze`, {
      method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ url: parsed.data.url }), signal: AbortSignal.timeout(60_000), cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ error: "The analysis service returned an invalid response." }));
    return NextResponse.json(data, { status: upstream.status, headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ error: "Connection to the video analysis service failed or timed out." }, { status: 502 });
  }
}
