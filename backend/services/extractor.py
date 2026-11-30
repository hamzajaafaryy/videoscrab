from __future__ import annotations

import asyncio
import ipaddress
import logging
import re
import socket
from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

VIDEO_EXTS = {"mp4", "webm", "mkv", "mov", "m4v", "avi", "ts", "m3u8", "mpd"}
AUDIO_EXTS = {"mp3", "m4a", "aac", "opus", "ogg", "wav", "flac", "weba"}
RESOLUTIONS = (2160, 1440, 1080, 720, 480, 360)
logger = logging.getLogger("videograbber.extractor")


class UnsafeUrlError(Exception):
    code = "INVALID_VIDEO_URL"


class ExtractionError(Exception):
    def __init__(self, message: str, code: str = "EXTRACTOR_ERROR"):
        super().__init__(message)
        self.code = code


def _safe_error_summary(exc: Exception) -> str:
    return re.sub(r"https?://\S+", "[source-url]", str(exc))[:300]


def _classify_download_error(exc: Exception) -> ExtractionError:
    message = str(exc).lower()
    if any(term in message for term in ("drm", "widevine", "playready", "fairplay", "encrypted media", "protected content", "content protection")):
        return ExtractionError("This video appears to use DRM or encrypted media and is not supported.", "DRM_PROTECTED")
    if "http error 404" in message or "http error 410" in message:
        return ExtractionError("This video link could not be found or has expired. Check the URL and try again.", "SOURCE_NOT_FOUND")
    if "sign in to confirm you're not a bot" in message or "confirm you're not a bot" in message:
        return ExtractionError("The source is temporarily blocking automated requests. Try again later.", "SOURCE_RATE_LIMITED")
    if any(term in message for term in ("login required", "log in", "sign in", "authentication required", "cookies", "members-only", "private video", "not authorized", "http error 401")):
        return ExtractionError("This video requires an account, permission, or access that VideoGrabber cannot provide.", "AUTHENTICATION_REQUIRED")
    if "http error 403" in message:
        return ExtractionError(
            "The source refused this request. It may be blocking automated access or restricting availability; VideoGrabber cannot bypass those limits. Try another publicly accessible link.",
            "SOURCE_ACCESS_DENIED",
        )
    if any(term in message for term in ("timed out", "timeout", "connection reset", "connection refused", "temporary failure", "name or service not known", "network is unreachable", "http error 5")):
        return ExtractionError("The source could not be reached. Check the link and try again.", "NETWORK_ERROR")
    if "unsupported url" in message or "no suitable extractor" in message:
        return ExtractionError("This website or video format is not supported by the current extractor.", "UNSUPPORTED_STREAM")
    return ExtractionError("The video could not be analyzed by the current extractor.", "EXTRACTOR_ERROR")


def _run_extractor(url: str, force_generic: bool = False) -> dict | None:
    options = {
        "quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True,
        "socket_timeout": 20, "retries": 2, "extractor_retries": 2, "ignoreerrors": False,
    }
    if force_generic:
        options["force_generic_extractor"] = True
    with YoutubeDL(options) as ydl:
        return ydl.extract_info(url, download=False)


async def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeUrlError("Only public HTTP/HTTPS URLs are allowed.")
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeUrlError("Private network addresses are not allowed.")
    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo, host, parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except (socket.gaierror, OSError, ValueError):
        raise UnsafeUrlError("The host could not be resolved safely.")
    if not records:
        raise UnsafeUrlError("The host could not be resolved safely.")
    for record in records:
        address = ipaddress.ip_address(record[4][0].split("%")[0])
        if not address.is_global:
            raise UnsafeUrlError("Private, loopback, link-local and metadata addresses are blocked.")


def _extract(url: str) -> dict:
    try:
        info = _run_extractor(url)
    except DownloadError as exc:
        primary_error = _classify_download_error(exc)
        if primary_error.code not in {"UNSUPPORTED_STREAM", "EXTRACTOR_ERROR"}:
            logger.warning("video_extract_failed code=%s reason=%s", primary_error.code, _safe_error_summary(exc))
            raise primary_error from exc
        logger.info("video_extract_retry strategy=generic reason=%s", primary_error.code)
        try:
            info = _run_extractor(url, force_generic=True)
        except DownloadError:
            logger.warning("video_extract_failed code=%s strategy=generic", primary_error.code)
            raise primary_error from exc
    if not info:
        raise ExtractionError("The source did not return video information.", "UNSUPPORTED_STREAM")
    if info.get("is_live"):
        raise ExtractionError("Live streams are not available for download.", "UNSUPPORTED_STREAM")
    if not info.get("formats") and not info.get("has_drm"):
        try:
            generic_info = _run_extractor(url, force_generic=True)
            if generic_info and generic_info.get("formats"):
                info = generic_info
        except DownloadError:
            logger.debug("generic extractor retry returned no formats")

    video_ext = (info.get("video_ext") or "").lower()
    audio_ext = (info.get("audio_ext") or "").lower()
    direct_ext = Path(urlparse(url).path).suffix.lower().lstrip(".")
    streams = []
    seen_ids = set()
    has_drm = bool(info.get("has_drm")) or any(item.get("has_drm") for item in (info.get("formats") or []))
    for item in info.get("formats") or []:
        if item.get("has_drm") or not item.get("url"):
            continue
        format_id = str(item.get("format_id") or ("best" if item.get("direct") or info.get("direct") else ""))
        if not format_id or format_id in seen_ids:
            continue
        seen_ids.add(format_id)
        ext = (item.get("ext") or direct_ext or "").lower()
        vcodec, acodec = item.get("vcodec"), item.get("acodec")
        direct = bool(item.get("direct") or info.get("direct"))
        has_video = (vcodec not in (None, "none")) or direct and (video_ext in VIDEO_EXTS or ext in VIDEO_EXTS or bool(item.get("height")))
        has_audio = (acodec not in (None, "none")) or direct and (
            audio_ext in AUDIO_EXTS or (ext in {"mp4", "webm", "mkv", "mov", "m4v", "avi"} and bool(has_video))
        )
        if direct and not has_video and not has_audio:
            has_video = ext in VIDEO_EXTS
            has_audio = ext in AUDIO_EXTS
        if not has_video and not has_audio:
            continue
        height = item.get("height")
        resolution = item.get("resolution") or (f"{height}p" if height else "Audio only" if has_audio else "Video")
        streams.append({
            "format_id": format_id, "ext": ext or None,
            "resolution": resolution, "height": height, "filesize": item.get("filesize") or item.get("filesize_approx"),
            "vcodec": vcodec, "acodec": acodec, "fps": item.get("fps"),
            "has_audio": bool(has_audio), "has_video": bool(has_video),
            "direct": direct, "category": "raw", "label": f"{resolution} · {ext or 'stream'}",
            "requires_merge": bool(has_video and not has_audio),
        })

    # Some direct URLs have no formats array in extractor metadata.
    if not streams and direct_ext in VIDEO_EXTS | AUDIO_EXTS:
        is_video = direct_ext in VIDEO_EXTS
        streams.append({
            "format_id": str(info.get("format_id") or "best"), "ext": direct_ext,
            "resolution": f"{info.get('height')}p" if info.get("height") else ("Video" if is_video else "Audio only"),
            "height": info.get("height"), "filesize": info.get("filesize"),
            "vcodec": info.get("vcodec"), "acodec": info.get("acodec"),
            "fps": info.get("fps"), "has_audio": (info.get("acodec") not in (None, "none")) or (info.get("audio_ext") in AUDIO_EXTS) or direct_ext in {"mp4", "webm", "mkv", "mov", "m4v", "avi"}, "has_video": is_video,
            "direct": True, "category": "raw", "label": f"Direct {direct_ext.upper()}",
            "requires_merge": False,
        })

    if not streams:
        if has_drm:
            raise ExtractionError("This video appears to be DRM-protected or encrypted and cannot be downloaded.", "DRM_PROTECTED")
        raise ExtractionError("The source did not expose a downloadable audio or video stream.", "UNSUPPORTED_STREAM")

    curated = []
    video_streams = [f for f in streams if f["has_video"]]
    if video_streams:
        curated.append({
            "format_id": "preset:best_mp4", "ext": "mp4", "resolution": "Best available",
            "height": max((f["height"] or 0 for f in video_streams), default=0) or None,
            "filesize": None, "vcodec": "Best", "acodec": "Best", "fps": None,
            "has_audio": True, "has_video": True, "direct": False, "category": "video",
            "label": "Best quality · MP4", "requires_merge": True,
        })
        available_heights = sorted({f["height"] for f in video_streams if f["height"]}, reverse=True)
        for height in available_heights:
            candidates = [f for f in video_streams if f["height"] == height]
            best = max(candidates, key=lambda f: (bool(f["has_audio"]), f["filesize"] or 0, f["fps"] or 0))
            curated.append({
                **best, "format_id": f"preset:video:{height}",
                "category": "video", "label": f"{height}p · MP4",
                "ext": "mp4", "has_audio": True,
                "requires_merge": not best["has_audio"],
            })
    audio_streams = [f for f in streams if f["has_audio"]]
    if audio_streams:
        curated.extend([
            {"format_id": "preset:audio_mp3", "ext": "mp3", "resolution": "192 kbps",
             "height": None, "filesize": None, "vcodec": "none", "acodec": "MP3",
             "fps": None, "has_audio": True, "has_video": False, "direct": False,
             "category": "audio", "label": "MP3 · 192 kbps", "requires_merge": True},
            {"format_id": "preset:audio_m4a", "ext": "m4a", "resolution": "AAC",
             "height": None, "filesize": None, "vcodec": "none", "acodec": "AAC",
             "fps": None, "has_audio": True, "has_video": False, "direct": False,
             "category": "audio", "label": "M4A · AAC", "requires_merge": True},
        ])
    for stream in streams:
        stream["category"] = "raw"
        curated.append(stream)

    logger.info("video_extract_success extractor=%s formats=%s", info.get("extractor_key") or info.get("extractor") or "unknown", len(curated))
    return {
        "id": str(info.get("id", "")), "title": info.get("title") or "Untitled video",
        "uploader": info.get("uploader") or info.get("channel") or info.get("creator"),
        "thumbnail": info.get("thumbnail"), "duration": info.get("duration"),
        "website": info.get("extractor_key") or info.get("extractor"),
        "webpage_url": info.get("webpage_url") or url,
        "video_ext": video_ext, "audio_ext": audio_ext, "formats": curated,
    }


async def analyze_public_video(url: str) -> dict:
    await validate_public_url(url)
    return await asyncio.to_thread(_extract, url)


def safe_filename(title: str, extension: str) -> str:
    name = (title or "VideoGrabber download").strip()
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", " ", name)
    name = re.sub(r"\s+", "-", name)
    name = re.sub(r"[^\w.\-]", "-", name, flags=re.UNICODE)
    name = re.sub(r"-{2,}", "-", name).strip("-. ")[:100] or "VideoGrabber-download"
    ext = extension.lower().lstrip(".")
    return f"{name}.{ext}"


def download_public_video(url: str, format_id: str, selected: dict, output_dir: str) -> str:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    if format_id == "preset:best_mp4":
        selector, postprocessors = "bestvideo*+bestaudio/best", [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}]
        merge, expected_ext = "mp4", ".mp4"
    elif format_id.startswith("preset:video:"):
        height = int(format_id.rsplit(":", 1)[1])
        selector, postprocessors, merge, expected_ext = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]", [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}], "mp4", ".mp4"
    elif format_id == "preset:audio_mp3":
        selector, postprocessors, merge, expected_ext = "bestaudio/best", [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}], "mp3", ".mp3"
    elif format_id == "preset:audio_m4a":
        selector, postprocessors, merge, expected_ext = "bestaudio[ext=m4a]/bestaudio/best", [{"key": "FFmpegExtractAudio", "preferredcodec": "m4a", "preferredquality": "192"}], "m4a", ".m4a"
    else:
        if selected.get("has_video"):
            selector = "best" if selected.get("direct") and format_id == "best" else f"{format_id}+bestaudio/{format_id}/best"
            postprocessors, merge, expected_ext = [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}], "mp4", ".mp4"
        else:
            selector = format_id
            postprocessors, merge = [], selected.get("ext") or "m4a"
            expected_ext = "." + (selected.get("ext") or "m4a")
    options = {
        "quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 30,
        "retries": 2, "fragment_retries": 2, "max_filesize": 500 * 1024 * 1024,
        "outtmpl": str(output / "source.%(ext)s"), "format": selector,
        "merge_output_format": merge if merge in {"mp4", "webm"} else None,
        "postprocessors": postprocessors, "restrictfilenames": True, "overwrites": False,
    }
    try:
        with YoutubeDL(options) as ydl:
            ydl.extract_info(url, download=True)
        files = [p for p in output.iterdir() if p.is_file() and not p.name.endswith((".part", ".ytdl"))]
        if not files:
            raise ExtractionError("The download did not produce a file.")
        matching = [p for p in files if p.suffix.lower() == expected_ext]
        result = max(matching or files, key=lambda p: p.stat().st_size)
        if result.stat().st_size > 500 * 1024 * 1024:
            raise ExtractionError("The file exceeds the 500 MB limit.")
        return str(result)
    except DownloadError as exc:
        classified = _classify_download_error(exc)
        logger.warning("video_download_failed code=%s reason=%s", classified.code, _safe_error_summary(exc))
        raise classified from exc
