import type { Metadata, Viewport } from "next";
import "./globals.css";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL;
export const metadata: Metadata = {
  ...(siteUrl ? { metadataBase: new URL(siteUrl) } : {}),
  title: { default: "VideoGrabber — Download Public Videos in Your Preferred Quality", template: "%s | VideoGrabber" },
  description: "Analyze supported public video links, choose an available quality, and download videos you are authorized to save. Fast, simple, and privacy-conscious.",
  applicationName: "VideoGrabber",
  keywords: ["video downloader", "download public videos", "online video downloader", "MP4 downloader", "video quality selector", "save videos online"],

  openGraph: {
    type: "website", ...(siteUrl ? { url: siteUrl } : {}), siteName: "VideoGrabber",
    title: "VideoGrabber — Download Public Videos in Your Preferred Quality",
    description: "Paste a supported public video URL, compare available formats, and download content you are authorized to save."
  },
  twitter: {
    card: "summary_large_image",
    title: "VideoGrabber — Simple Online Video Downloader",
    description: "Analyze public video links and choose the format that works for you."
  },
  robots: { index: Boolean(siteUrl), follow: true, googleBot: { index: Boolean(siteUrl), follow: true, "max-image-preview": "large" } }
};
export const viewport: Viewport = { themeColor: "#0b0b0b", colorScheme: "dark light", width: "device-width", initialScale: 1 };

const jsonLd = {
  "@context": "https://schema.org",
  "@type": "WebApplication",
  name: "VideoGrabber",
  applicationCategory: "MultimediaApplication",
  operatingSystem: "Any",
  description: "A web tool for analyzing supported public video URLs and downloading content users are authorized to save.",
  offers: { "@type": "Offer", price: "0", priceCurrency: "USD" }
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>
    <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    {children}
  </body></html>;
}