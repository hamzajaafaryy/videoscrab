import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL;
  if (!siteUrl) return [];
  const base = siteUrl.replace(/\/$/, "");
  return [
    { url: base, changeFrequency: "weekly", priority: 1 },
    { url: base + "/privacy", changeFrequency: "yearly", priority: 0.2 },
    { url: base + "/terms", changeFrequency: "yearly", priority: 0.2 },
  ];
}
