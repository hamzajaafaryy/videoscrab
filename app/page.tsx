"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import type { CSSProperties } from "react";
import {
  ArrowDownToLine, ArrowRight, Check, ChevronDown, CircleHelp, Clipboard,
  Download, FileAudio2, FileVideo2, Link2, LoaderCircle, Menu, ShieldCheck, Sparkles, X,
} from "lucide-react";

type Category = "video" | "audio" | "raw";
type Format = {
  format_id: string; ext?: string; resolution?: string; height?: number; filesize?: number;
  has_audio: boolean; has_video: boolean; vcodec?: string; acodec?: string; fps?: number;
  label?: string; category: Category; requires_merge?: boolean;
};
type Analysis = {
  id: string; title: string; uploader?: string; thumbnail?: string; duration?: number;
  website?: string; webpage_url: string; formats: Format[];
};
type RecentDownload = { id: string; title: string; filename: string; createdAt: string };

const platforms = ["TikTok", "Instagram", "Facebook", "X", "Vimeo", "Reddit", "Pinterest", "Dailymotion"];
const tabs: { id: Category; label: string }[] = [
  { id: "video", label: "Video + Audio" }, { id: "audio", label: "Audio Only" }, { id: "raw", label: "All Streams" },
];

function prettySize(bytes?: number) {
  if (!bytes) return "Size unavailable";
  const units = ["B", "KB", "MB", "GB"]; let n = bytes, i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return n.toFixed(i === 0 ? 0 : 1) + " " + units[i];
}
function prettyDuration(seconds?: number) {
  if (seconds == null) return "Duration unavailable";
  return [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60]
    .map((n, i) => i === 0 && n === 0 ? "" : String(n).padStart(i === 0 ? 1 : 2, "0"))
    .filter(Boolean).join(":");
}
function errorMessage(data: unknown, fallback: string) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return fallback;
  const payload = data as Record<string, unknown>;
  if (typeof payload.detail === "string" && payload.detail.trim()) return payload.detail;
  if (Array.isArray(payload.detail)) {
    const messages = payload.detail.flatMap((item) => {
      if (!item || typeof item !== "object" || !("msg" in item) || typeof item.msg !== "string") return [];
      return [item.msg];
    });
    if (messages.length) return messages.join(" ");
  }
  if (typeof payload.error === "string" && payload.error.trim()) return payload.error;
  return fallback;
}

export default function HomePage() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [category, setCategory] = useState<Category>("video");
  const [selected, setSelected] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [downloadError, setDownloadError] = useState("");
  const [downloadStatus, setDownloadStatus] = useState("");
  const [thumbnailFailed, setThumbnailFailed] = useState(false);
  const [recent, setRecent] = useState<RecentDownload[]>([]);
  const [clipboardBusy, setClipboardBusy] = useState(false);

  const visibleFormats = useMemo(() => (analysis?.formats || []).filter((f) => f.category === category), [analysis, category]);
  const chosen = visibleFormats.find((f) => f.format_id === selected) || visibleFormats[0];

  async function analyze() {
    setError(""); setDownloadError(""); setDownloadStatus(""); setAnalysis(null); setSelected("");
    let parsed: URL;
    const submittedUrl = url.trim();
    if (!submittedUrl) { setError("Paste a public video URL to continue."); return; }
    if (submittedUrl.length > 2048) { setError("This URL is too long. Use a link with 2,048 characters or fewer."); return; }
    try {
      parsed = new URL(submittedUrl);
    } catch { setError("Enter a complete URL, including https://."); return; }
    if (!["http:", "https:"].includes(parsed.protocol)) {
      setError("Only public HTTP and HTTPS links are supported.");
      return;
    }
    if (parsed.username || parsed.password) {
      setError("Links containing a username or password are not supported.");
      return;
    }
    setLoading(true);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: parsed.toString() }), cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "We couldn't analyze this video. Please try another public link."));
      setAnalysis(data); setThumbnailFailed(false);
      const initial = (data.formats || []).find((f: Format) => f.category === "video")
        || (data.formats || []).find((f: Format) => f.category === "audio")
        || (data.formats || [])[0];
      if (initial) { setCategory(initial.category); setSelected(initial.format_id); }
    } catch (e) { setError(e instanceof Error ? e.message : "Connection failed. Please try again."); }
    finally { setLoading(false); }
  }

  async function pasteClipboard() {
    setClipboardBusy(true); setError("");
    try {
      const value = await navigator.clipboard.readText();
      if (!value.trim()) throw new Error("Your clipboard is empty.");
      setUrl(value.trim());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Clipboard access is unavailable. Paste the link into the field.");
    } finally { setClipboardBusy(false); }
  }

  function clearAll() {
    setUrl(""); setError(""); setAnalysis(null); setSelected(""); setDownloadError(""); setDownloadStatus("");
    setThumbnailFailed(false); setCategory("video");
  }

  async function downloadSelected() {
    if (!analysis || !chosen || preparing) return;
    setPreparing(true); setDownloadError(""); setDownloadStatus("Preparing your file on the server…");
    try {
      const response = await fetch("/api/prepare-download", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: analysis.webpage_url || url, format_id: chosen.format_id }),
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(errorMessage(data, "Could not prepare this download."));
      if (!data.ticket_url || !data.filename) throw new Error("The server returned an incomplete download ticket.");
      const ticketPath = data.ticket_url.startsWith("/") ? data.ticket_url : new URL(data.ticket_url).pathname;
      const link = document.createElement("a");
      link.href = ticketPath; link.download = data.filename; link.rel = "noopener";
      document.body.appendChild(link); link.click(); link.remove();
      setDownloadStatus("Your download is ready and has been sent to your browser.");
      setRecent((items) => [{ id: crypto.randomUUID(), title: analysis.title, filename: data.filename, createdAt: new Date().toLocaleTimeString() }, ...items].slice(0, 8));
    } catch (e) {
      setDownloadError(e instanceof Error ? e.message : "Download failed. Please try another format.");
      setDownloadStatus("");
    } finally { setPreparing(false); }
  }

  return <main>
    <header className="site-header">
      <Link className="brand" href="/" aria-label="VideoGrabber home"><span className="brand-mark"><ArrowDownToLine size={22} strokeWidth={2.8}/></span><span>video<span className="brand-accent">grabber</span></span></Link>
      <nav className={menuOpen ? "nav-links nav-open" : "nav-links"}>
        <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a>
        <a href="#supported" onClick={() => setMenuOpen(false)}>Supported sites</a>
        <a href="#faq" onClick={() => setMenuOpen(false)}>FAQ</a>
      </nav>
      <a className="header-cta" href="#downloader">Start downloading <ArrowRight size={16}/></a>
      <button className="mobile-menu" aria-label="Toggle navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X/> : <Menu/>}</button>
    </header>

    <section className="hero" id="downloader">
      <div className="hero-glow"/>
      <div className="eyebrow"><span className="eyebrow-dot"/> SIMPLE. FAST. IN YOUR CONTROL.</div>
      <h1>Your video.<br/><span>Your quality.</span></h1>
      <p className="hero-copy">Paste a public video link, explore the available formats, and save the content you have permission to download.</p>

      <div className="download-panel">
        <label htmlFor="video-url">VIDEO URL</label>
        <div className="url-row">
          <Link2 className="url-icon" size={19}/>
          <input id="video-url" value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === "Enter" && analyze()} placeholder="Paste a video page or direct media link..." autoComplete="url" maxLength={2048}/>
          {url && <button className="clear-btn" aria-label="Clear URL" onClick={clearAll}><X size={17}/></button>}
          <button className="analyze-btn" onClick={analyze} disabled={loading || !url.trim()}>{loading ? <><LoaderCircle className="spin" size={17}/> Analyzing</> : <>Analyze video <ArrowRight size={17}/></>}</button>
        </div>
        <div className="panel-foot">
          <span><ShieldCheck size={15}/> Public pages and direct media links only</span>
          <span style={{display:"flex",gap:12,alignItems:"center"}}>
            <button type="button" onClick={pasteClipboard} disabled={clipboardBusy} style={subtleButton}>{clipboardBusy ? "Reading…" : <><Clipboard size={14}/> Paste from clipboard</>}</button>
            <button type="button" onClick={clearAll} style={subtleButton}>Clear</button>
          </span>
        </div>
        {error && <div className="error-box" role="alert"><CircleHelp size={17}/>{error}</div>}
        {loading && <div className="loading-line"><span/></div>}

        {analysis && <div className="result-card">
          <div className="result-heading"><span className="result-tag"><Check size={13}/> ANALYSIS COMPLETE</span><button className="clear-result" onClick={() => {setAnalysis(null);setSelected("");}}>Clear result</button></div>
          <div className="result-main">
            {analysis.thumbnail && !thumbnailFailed
              ? <img className="thumbnail" src={analysis.thumbnail} alt="" referrerPolicy="no-referrer" onError={() => setThumbnailFailed(true)}/>
              : <div className="thumbnail placeholder"><FileVideo2/></div>}
            <div className="result-info">
              <strong>{analysis.title}</strong>
              {analysis.uploader && <span>By {analysis.uploader}</span>}
              <span>{analysis.website || "Video source"} · {prettyDuration(analysis.duration)}</span>
            </div>
          </div>

          <div className="format-tabs" role="tablist" aria-label="Format categories">
            {tabs.map((tab) => <button key={tab.id} role="tab" aria-selected={category === tab.id}
              onClick={() => {setCategory(tab.id);setSelected("");setDownloadError("");setDownloadStatus("");}}
              className={category === tab.id ? "format-tab active" : "format-tab"}>{tab.label}</button>)}
          </div>

          {visibleFormats.length === 0
            ? <div className="empty-formats">No formats are available in this category for this video.</div>
            : <div className="format-cards">
                {visibleFormats.map((f) => <button key={f.format_id} type="button"
                  onClick={() => {setSelected(f.format_id);setDownloadError("");setDownloadStatus("");}}
                  className={chosen?.format_id === f.format_id ? "format-card selected" : "format-card"}>
                  <span className="format-card-top"><b>{f.label || f.resolution || "Available stream"}</b>{chosen?.format_id === f.format_id && <Check size={16}/>}</span>
                  <span>{f.ext?.toUpperCase() || "FORMAT"} · {f.vcodec && f.vcodec !== "none" ? f.vcodec : f.acodec || (f.has_video ? "Video" : "Audio")}</span>
                  <span>{f.fps ? f.fps + " FPS · " : ""}{f.has_audio ? "Audio included" : f.requires_merge ? "Audio will be merged" : f.has_video ? "Video only" : "Audio"}</span>
                  <span className="format-card-size">{prettySize(f.filesize)}</span>
                </button>)}
              </div>}

          <button className="analyze-btn download-action" onClick={downloadSelected} disabled={!chosen || preparing}>
            {preparing ? <><LoaderCircle className="spin" size={17}/> Preparing download</> : <><Download size={17}/> Prepare & download</>}
          </button>
          {downloadStatus && <div className="download-status" role="status"><Check size={16}/>{downloadStatus}</div>}
          {downloadError && <div className="error-box" role="alert"><CircleHelp size={17}/>{downloadError}</div>}
          <div className="notice"><ShieldCheck size={16}/> Only save videos you own or are authorized to download. Private, DRM-protected, and restricted content is not supported.</div>
        </div>}
      </div>
      {recent.length > 0 && <div className="recent-downloads"><div className="recent-title">RECENT DOWNLOADS</div>{recent.map((item) => <div className="recent-item" key={item.id}><Check size={15}/><span><b>{item.filename}</b><small>{item.title} · {item.createdAt}</small></span></div>)}</div>}
      <div className="platform-line"><span>WORKS WITH COMPATIBLE PUBLIC LINKS</span><div>{platforms.map((p) => <span key={p}>{p}</span>)}</div></div>
    </section>

    <section className="trust-strip"><div><ShieldCheck/><span><b>Privacy minded</b><small>No account required to analyze</small></span></div><div><Sparkles/><span><b>Quality choices</b><small>Only formats actually found</small></span></div><div><Download/><span><b>Simple workflow</b><small>Paste, analyze, choose</small></span></div></section>

    <section className="content-section" id="how-it-works">
      <div className="section-kicker">THREE SIMPLE STEPS</div><h2>From link to file.<br/><span>Without the clutter.</span></h2>
      <div className="steps-grid">
        <article className="step-card"><span className="step-number">01</span><div className="step-icon"><Link2/></div><h3>Paste a video link</h3><p>Copy the URL of a publicly accessible video from a compatible website and paste it into VideoGrabber.</p></article>
        <article className="step-card"><span className="step-number">02</span><div className="step-icon"><Sparkles/></div><h3>Analyze available formats</h3><p>Our extraction service checks the source and lists curated qualities, raw streams, and audio formats.</p></article>
        <article className="step-card"><span className="step-number">03</span><div className="step-icon"><ArrowDownToLine/></div><h3>Choose and download</h3><p>Select a format and receive a short-lived download link for your ready-to-play file.</p></article>
      </div>
    </section>

    <section className="supported-section" id="supported">
      <div className="supported-copy"><div className="section-kicker">COMPATIBILITY</div><h2>One place for<br/><span>your video links.</span></h2><p>VideoGrabber uses yt-dlp for public video pages and direct media links, including MP4, WebM, MOV, HLS, and DASH streams. Compatibility can vary by video, region, and changes made by each platform.</p></div>
      <div className="platform-grid">{platforms.map((p, i) => <div className="platform-tile" key={p}><span className="platform-symbol">{["♪","◎","f","𝕏","V","r","P","▶"][i]}</span><span>{p}</span><span className="tile-arrow">↗</span></div>)}<div className="platform-tile"><span className="platform-symbol"><FileVideo2/></span><span>Direct MP4 / WebM</span><span className="tile-arrow">↗</span></div><div className="platform-tile"><span className="platform-symbol"><FileAudio2/></span><span>MP3 / M4A</span><span className="tile-arrow">↗</span></div></div>
    </section>

    <section className="faq-section" id="faq"><div className="section-kicker">GOOD TO KNOW</div><h2>Frequently asked <span>questions.</span></h2>
      <div className="faq-list">
        <details><summary>How does VideoGrabber work?<ChevronDown/></summary><p>Paste a public video URL and select Analyze. The extraction service checks whether the source is supported and returns the formats it can access. Choose a quality to prepare a downloadable file.</p></details>
        <details><summary>Which links are supported?<ChevronDown/></summary><p>Public video pages supported by yt-dlp and direct media links such as MP4, WebM, MOV, HLS, or DASH may work. Support depends on the source exposing a downloadable stream; not every URL is guaranteed to work.</p></details>
        <details><summary>Can I download private or protected videos?<ChevronDown/></summary><p>No. VideoGrabber does not bypass DRM, login requirements, paywalls, private settings, or other access restrictions.</p></details>
        <details><summary>Can I choose 1080p or 4K?<ChevronDown/></summary><p>Available qualities depend on the original video and formats exposed by its source. The format selector only shows formats returned by the extractor.</p></details>
        <details><summary>Why does a download sometimes fail?<ChevronDown/></summary><p>Some sources restrict automated access, remove a format, or require media components that are unavailable. Try another available format or a different public source.</p></details>
      </div>
    </section>

    <footer className="site-footer"><Link className="brand" href="/"><span className="brand-mark"><ArrowDownToLine size={20}/></span><span>video<span className="brand-accent">grabber</span></span></Link><p>Save what you have permission to keep.</p><div><a href="/privacy">Privacy</a><a href="/terms">Terms</a></div><small>© {new Date().getFullYear()} VideoGrabber. All rights reserved.</small></footer>
  </main>;
}

const subtleButton: CSSProperties = {
  display: "inline-flex", alignItems: "center", gap: 5, border: 0, background: "transparent",
  color: "inherit", cursor: "pointer", font: "inherit", padding: "4px 0",
};
