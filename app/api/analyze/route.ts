import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";

const schema = z.object({ url: z.string().url().max(2048) });

function normalizeError(data: unknown) {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail?: unknown }).detail;
    if (detail && typeof detail === "object") {
      const value = detail as { message?: unknown; code?: unknown };
      return {
        error: typeof value.message === "string" ? value.message : "Video analysis failed.",
        ...(typeof value.code === "string" ? { code: value.code } : {}),
      };
    }
  }
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail?: unknown }).detail;
    if (typeof detail === "string") return { error: detail };
  }
  return data;
}

export async function POST(request: NextRequest) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Please enter a valid video URL." }, { status: 400 });
  }

  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json({ error: "Please enter a valid video URL." }, { status: 400 });
  }

  const url = new URL(parsed.data.url);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
    return NextResponse.json({ error: "Only public HTTP and HTTPS links are supported." }, { status: 400 });
  }

  const api = process.env.VIDEO_API_URL;
  const token = process.env.VIDEO_API_TOKEN;
  if (!api || !token) {
    return NextResponse.json(
      { error: "Video analysis service is not configured yet. Please try again later." },
      { status: 503 },
    );
  }

  try {
    const upstream = await fetch(`${api.replace(/\/$/, "")}/api/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify({ url: parsed.data.url }),
      signal: AbortSignal.timeout(30_000),
      cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ error: "The analysis service returned an invalid response." }));
    return NextResponse.json(
      upstream.ok ? data : normalizeError(data),
      { status: upstream.status, headers: { "Cache-Control": "no-store" } },
    );
  } catch {
    return NextResponse.json(
      { error: "Connection to the video analysis service failed. Please try again." },
      { status: 502 },
    );
  }
}
