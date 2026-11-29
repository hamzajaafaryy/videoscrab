"use client";

import Link from "next/link";

import { useState } from "react";
import { ArrowDownToLine, ArrowRight, Check, ChevronDown, CircleHelp, Download, FileVideo2, Link2, LoaderCircle, Menu, ShieldCheck, Sparkles, X } from "lucide-react";

type Format = { format_id: string; ext?: string; resolution?: string; height?: number; filesize?: number; has_audio: boolean; has_video: boolean; protocol?: string; format_note?: string };
type Analysis = { id: string; title: string; thumbnail?: string; duration?: number; website?: string; webpage_url: string; formats: Format[] };

const platforms = ["YouTube", "TikTok", "Instagram", "Facebook", "X", "Vimeo", "Reddit", "Pinterest", "Twitch", "SoundCloud", "Dailymotion"];\nconst platformSymbols: Record<string, string> = { YouTube: "▶", TikTok: "♪", Instagram: "◎", Facebook: "f", X: "𝕏", Vimeo: "V", Reddit: "r", Pinterest: "P", Twitch: "▣", SoundCloud: "♫", Dailymotion: "▶" };

function prettySize(bytes?: number) {
  if (!bytes) return "Size unavailable";
  const units = ["B", "KB", "MB", "GB"];
  let n = bytes, i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return n.toFixed(i === 0 ? 0 : 1) + " " + units[i];
}
function prettyDuration(seconds?: number) {
  if (!seconds) return "Duration unavailable";
  return [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60]
    .map((n, i) => i === 0 && n === 0 ? "" : String(n).padStart(i === 0 ? 1 : 2, "0"))
    .filter(Boolean).join(":");
}

export default function HomePage() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [selected, setSelected] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState("");

  async function analyze() {
    setError(""); setAnalysis(null); setSelected("");
    let parsed: URL;
    try { parsed = new URL(url.trim()); if (!["http:", "https:"].includes(parsed.protocol)) throw new Error(); }
    catch { setError("Please enter a valid video URL."); return; }
    setLoading(true);
    try {
      const response = await fetch("/api/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: parsed.toString() }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error || "We couldn't analyze this video. Please try another public link.");
      setAnalysis(data);
      const best = [...(data.formats || [])].filter((f: Format) => f.has_video).sort((a: Format, b: Format) => (b.height || 0) - (a.height || 0))[0];
      if (best) setSelected(best.format_id);
      if (!best && data.formats?.length) setSelected(data.formats[0].format_id);
    } catch (e) { setError(e instanceof Error ? e.message : "Connection failed. Please try again."); }
    finally { setLoading(false); }
  }

  const chosen = analysis?.formats.find((f) => f.format_id === selected);

  async function downloadSelected() {
    if (!analysis || !chosen || downloading) return;
    setDownloading(true);
    setDownloadError("");
    try {
      const response = await fetch("/api/download", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: analysis.webpage_url || url, format_id: selected }) });
      if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.error || "Download failed. Please try again."); }
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = objectUrl; link.download = "videograbber-video";
      document.body.appendChild(link); link.click(); link.remove(); window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
    } catch (e) { setDownloadError(e instanceof Error ? e.message : "Download failed. Please try again."); }
    finally { setDownloading(false); }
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
          <input id="video-url" value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => e.key === "Enter" && analyze()} placeholder="Paste your video link here..." autoComplete="url"/>
          {url && <button className="clear-btn" aria-label="Clear URL" onClick={() => { setUrl(""); setError(""); setAnalysis(null); }}><X size={17}/></button>}
          <button className="analyze-btn" onClick={analyze} disabled={loading || !url.trim()}>{loading ? <><LoaderCircle className="spin" size={17}/> Analyzing</> : <>Analyze video <ArrowRight size={17}/></>}</button>
        </div>
        <div className="panel-foot"><span><ShieldCheck size={15}/> Public links only</span><span>MP4 · WebM · Audio formats when available</span></div>
        {error && <div className="error-box" role="alert"><CircleHelp size={17}/>{error}</div>}
        {loading && <div className="loading-line"><span/></div>}
        {analysis && <div className="result-card">
          <div className="result-heading"><span className="result-tag"><Check size={13}/> ANALYSIS COMPLETE</span><button className="clear-result" onClick={() => setAnalysis(null)}>Clear</button></div>
          <div className="result-main">
            {analysis.thumbnail ? <img className="thumbnail" src={analysis.thumbnail} alt="" referrerPolicy="no-referrer"/> : <div className="thumbnail placeholder"><FileVideo2/></div>}
            <div className="result-info"><strong>{analysis.title}</strong><span>{analysis.website || "Video source"} · {prettyDuration(analysis.duration)}</span></div>
          </div>
          <label className="format-label" htmlFor="format-choice">AVAILABLE FORMATS</label>
          <select id="format-choice" value={selected} onChange={(e) => setSelected(e.target.value)}>
            {analysis.formats.map((f) => <option key={f.format_id} value={f.format_id}>{f.resolution || (f.has_video ? "Video" : "Audio")} · {f.ext || "format"} · {f.protocol?.includes("m3u8") ? "HLS" : f.protocol?.includes("dash") ? "DASH" : f.format_note || (f.has_audio ? "with audio" : "video only")}</option>)}
          </select>
          <div className="format-meta"><span>{chosen?.resolution || "Format selected"}</span><span>{prettySize(chosen?.filesize)}</span><span>{chosen?.has_audio ? "Audio included" : "Separate audio may be needed"}</span></div>
          <button className="analyze-btn download-action" onClick={downloadSelected} disabled={!chosen || downloading}>{downloading ? <><LoaderCircle className="spin" size={17}/> Preparing download</> : <><Download size={17}/> Download selected format</>}</button>{downloadError && <div className="error-box" role="alert"><CircleHelp size={17}/>{downloadError}</div>}<div className="notice"><ShieldCheck size={16}/> Only save videos you own or are authorized to download. Private, DRM-protected, and restricted content is not supported.</div>
        </div>}
      </div>
      <div className="platform-line"><span>WORKS WITH COMPATIBLE PUBLIC LINKS</span><div>{platforms.map((p) => <span key={p}>{p}</span>)}</div></div>
    </section>

    <section className="trust-strip"><div><ShieldCheck/><span><b>Privacy minded</b><small>No account required to analyze</small></span></div><div><Sparkles/><span><b>Quality choices</b><small>Only formats actually found</small></span></div><div><Download/><span><b>Simple workflow</b><small>Paste, analyze, choose</small></span></div></section>

    <section className="content-section" id="how-it-works">
      <div className="section-kicker">THREE SIMPLE STEPS</div><h2>From link to file.<br/><span>Without the clutter.</span></h2>
      <div className="steps-grid">
        <article className="step-card"><span className="step-number">01</span><div className="step-icon"><Link2/></div><h3>Paste a video link</h3><p>Copy the URL of a publicly accessible video from a compatible website and paste it into VideoGrabber.</p></article>
        <article className="step-card"><span className="step-number">02</span><div className="step-icon"><Sparkles/></div><h3>Analyze available formats</h3><p>Our extraction service checks the link and lists the video qualities and formats it can access.</p></article>
        <article className="step-card"><span className="step-number">03</span><div className="step-icon"><ArrowDownToLine/></div><h3>Choose and download</h3><p>Select an available quality and prepare your file. Download only content you have the right to save.</p></article>
      </div>
    </section>

    <section className="supported-section" id="supported">
      <div className="supported-copy"><div className="section-kicker">COMPATIBILITY</div><h2>One place for<br/><span>your video links.</span></h2><p>VideoGrabber uses yt-dlp to support a wide range of public video sources. Compatibility can vary by video, region, and changes made by each platform.</p></div>
      <div className="platform-grid">{platforms.map((p, i) => <div className="platform-tile" key={p}><span className="platform-symbol">{platformSymbols[p] || "▶"}</span><span>{p}</span><span className="tile-arrow">↗</span></div>)}<div className="platform-tile"><span className="platform-symbol"><FileVideo2/></span><span>Direct MP4</span><span className="tile-arrow">↗</span></div><div className="platform-tile"><span className="platform-symbol">＋</span><span>More supported sites</span><span className="tile-arrow">↗</span></div></div>
    </section>

    <section className="faq-section" id="faq"><div className="section-kicker">GOOD TO KNOW</div><h2>Frequently asked <span>questions.</span></h2>
      <div className="faq-list">
        <details><summary>How does VideoGrabber work?<ChevronDown/></summary><p>Paste a public video URL and select Analyze. The extraction service checks whether the source is supported and returns the formats it can access. You can then choose an available quality.</p></details>
        <details><summary>Which websites are supported?<ChevronDown/></summary><p>VideoGrabber uses yt-dlp and may work with compatible public videos from services such as YouTube, TikTok, Instagram, Facebook, X, Vimeo, Reddit, Pinterest, Twitch, SoundCloud, and Dailymotion. Support is not guaranteed for every URL.</p></details>
        <details><summary>Can I download private or protected videos?<ChevronDown/></summary><p>No. VideoGrabber does not bypass DRM, login requirements, paywalls, private settings, or other access restrictions. A video must be publicly accessible and you must have permission to download it.</p></details>
        <details><summary>Can I choose 1080p or 4K?<ChevronDown/></summary><p>Available qualities depend on the original video and the formats exposed by its source. The format selector only shows qualities returned by the extractor.</p></details>
        <details><summary>Is VideoGrabber free to use?<ChevronDown/></summary><p>The initial service is designed as a free web tool. Usage limits may apply to protect service reliability and prevent abuse.</p></details>
      </div>
    </section>

    <footer className="site-footer"><Link className="brand" href="/"><span className="brand-mark"><ArrowDownToLine size={20}/></span><span>video<span className="brand-accent">grabber</span></span></Link><p>Save what you have permission to keep.</p><div><a href="/privacy">Privacy</a><a href="/terms">Terms</a></div><small>© {new Date().getFullYear()} VideoGrabber. All rights reserved.</small></footer>
  </main>;
}