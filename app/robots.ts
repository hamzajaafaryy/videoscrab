import type { MetadataRoute } from "next";
export default function robots(): MetadataRoute.Robots {
  const base = process.env.NEXT_PUBLIC_SITE_URL || "https://videograbber.example";
  return { rules: { userAgent: "*", allow: "/", disallow: ["/api/", "/downloads/"] }, sitemap: base + "/sitemap.xml", host: base };
}