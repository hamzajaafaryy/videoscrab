import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


class UnsafeUrlError(Exception):
    pass


class ExtractionError(Exception):
    pass


async def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise UnsafeUrlError()
    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeUrlError()
    try:
        records = await asyncio.to_thread(socket.getaddrinfo, host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError):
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
        # YouTube's anti-bot challenge is not evidence that a video is private
        # or requires an account. Keep it distinct from genuine access errors.
        if "sign in to confirm you're not a bot" in message or "confirm you're not a bot" in message:
            raise ExtractionError("YouTube is temporarily blocking automated requests from the server. Please try again later.") from exc
        if any(x in message for x in ("private", "login required", "members-only", "drm", "http error 401", "http error 403")):
            raise ExtractionError("This video cannot be accessed or downloaded.") from exc
        raise ExtractionError("This website or video is not currently supported.") from exc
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


def download_public_video(url: str, format_id: str, selected: dict, output_dir: str) -> str:
    """Download one selected format into a temporary directory.

    Production workers also need outbound network restrictions to prevent
    redirect-based SSRF and must run with strict CPU, memory, and time limits.
    """
    from pathlib import Path

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    is_video = bool(selected.get("has_video"))
    is_audio = bool(selected.get("has_audio"))
    format_selector = f"{format_id}+bestaudio/best" if is_video and not is_audio else format_id
    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "retries": 1,
        "fragment_retries": 1,
        "max_filesize": 500 * 1024 * 1024,
        "outtmpl": str(output / "videograbber.%(ext)s"),
        "format": format_selector,
        "merge_output_format": "mp4",
        "restrictfilenames": True,
        "overwrites": False,
    }
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)
            requested = info.get("requested_downloads") or []
            candidates = [Path(item["filepath"]) for item in requested if item.get("filepath")]
            candidates.extend(output.glob("videograbber.*"))
            for candidate in candidates:
                if candidate.is_file() and not candidate.name.endswith((".part", ".ytdl")):
                    return str(candidate)
    except DownloadError as exc:
        raise ExtractionError("The selected video format could not be downloaded.") from exc
    raise ExtractionError("The download did not produce a playable file.")
