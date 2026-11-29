import asyncio
import ipaddress
import socket
from urllib.parse import urlparse
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

class UnsafeUrlError(Exception): pass
class ExtractionError(Exception): pass

async def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeUrlError()
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeUrlError()
    try:
        records = await asyncio.to_thread(socket.getaddrinfo, host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise UnsafeUrlError()
    if not records:
        raise UnsafeUrlError()
    for record in records:
        address = ipaddress.ip_address(record[4][0].split("%")[0])
        if not address.is_global:
            raise UnsafeUrlError()

def _extract(url: str) -> dict:
    options = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 15, "retries": 1, "extractor_retries": 1}
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as exc:
        message = str(exc).lower()
        if any(x in message for x in ("private", "login", "sign in", "members-only", "drm")):
            raise ExtractionError("This video cannot be accessed or downloaded.")
        raise ExtractionError("This website or video is not currently supported.")
    if not info or info.get("is_live"):
        raise ExtractionError("This video is not available for download.")
    formats = []
    for item in info.get("formats") or []:
        if not item.get("url") or item.get("has_drm"):
            continue
        formats.append({
            "format_id": str(item.get("format_id", "")),
            "ext": item.get("ext"),
            "resolution": item.get("resolution") or (f"{item.get('height')}p" if item.get("height") else "Audio only" if item.get("vcodec") == "none" else "Unknown"),
            "height": item.get("height"),
            "filesize": item.get("filesize") or item.get("filesize_approx"),
            "vcodec": item.get("vcodec"),
            "acodec": item.get("acodec"),
            "has_audio": item.get("acodec") not in (None, "none"),
            "has_video": item.get("vcodec") not in (None, "none"),
        })
    return {
        "id": str(info.get("id", "")), "title": info.get("title") or "Untitled video",
        "thumbnail": info.get("thumbnail"), "duration": info.get("duration"),
        "website": info.get("extractor_key") or info.get("extractor"),
        "webpage_url": info.get("webpage_url") or "",
        "formats": formats
    }

async def analyze_public_video(url: str) -> dict:
    await validate_public_url(url)
    return await asyncio.to_thread(_extract, url)
