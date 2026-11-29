import asyncio
import ipaddress
import logging
import re
import socket
from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError


logger = logging.getLogger("videograbber.extractor")


def _safe_error_summary(exc: Exception) -> str:
    return re.sub(r"https?://\\S+", "[source-url]", str(exc))[:300]


class UnsafeUrlError(Exception):
    code = "INVALID_VIDEO_URL"


class ExtractionError(Exception):
    def __init__(self, message: str, code: str = "EXTRACTOR_ERROR"):
        super().__init__(message)
        self.code = code


def _is_public_address(value: str) -> bool:
    address = ipaddress.ip_address(value.split("%")[0])
    return address.is_global


async def validate_public_url(url: str) -> None:
    parsed = urlparse(url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise UnsafeUrlError()

    host = parsed.hostname.lower().rstrip(".")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise UnsafeUrlError()

    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo,
            host,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except (socket.gaierror, OSError):
        raise UnsafeUrlError() from None

    if not records:
        raise UnsafeUrlError()
    try:
        if any(not _is_public_address(record[4][0]) for record in records):
            raise UnsafeUrlError()
    except ValueError:
        raise UnsafeUrlError() from None


def _classify_download_error(exc: Exception) -> ExtractionError:
    message = str(exc).lower()

    drm_terms = (
        "drm",
        "widevine",
        "playready",
        "fairplay",
        "encrypted media",
        "protected content",
        "content protection",
    )
    auth_terms = (
        "login required",
        "log in",
        "sign in",
        "authentication required",
        "cookies",
        "members-only",
        "private video",
        "not authorized",
        "http error 401",
        "http error 403",
    )
    network_terms = (
        "timed out",
        "timeout",
        "connection reset",
        "connection refused",
        "temporary failure",
        "name or service not known",
        "network is unreachable",
        "http error 5",
    )

    if any(term in message for term in drm_terms):
        return ExtractionError(
            "This video appears to use DRM or encrypted media and is not supported.",
            "DRM_PROTECTED",
        )
    if any(term in message for term in auth_terms):
        return ExtractionError(
            "This video requires an account, permission, or access that VideoGrabber cannot provide.",
            "AUTHENTICATION_REQUIRED",
        )
    if any(term in message for term in network_terms):
        return ExtractionError(
            "The source could not be reached. Check the link and try again.",
            "NETWORK_ERROR",
        )
    if "unsupported url" in message or "no suitable extractor" in message:
        return ExtractionError(
            "This website or video format is not supported by the current extractor.",
            "UNSUPPORTED_STREAM",
        )
    return ExtractionError(
        "The video could not be analyzed by the current extractor.",
        "EXTRACTOR_ERROR",
    )


def _run_extractor(url: str, force_generic: bool = False) -> dict | None:
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 15,
        "retries": 1,
        "extractor_retries": 1,
        "ignoreerrors": False,
    }
    if force_generic:
        options["force_generic_extractor"] = True
    with YoutubeDL(options) as ydl:
        return ydl.extract_info(url, download=False)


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
        raise ExtractionError(
            "The source did not return video information.",
            "UNSUPPORTED_STREAM",
        )
    if info.get("is_live"):
        raise ExtractionError(
            "Live streams are not available for download.",
            "UNSUPPORTED_STREAM",
        )

    raw_formats = info.get("formats") or []
    if not raw_formats and not info.get("has_drm"):
        # Some generic/direct media URLs expose formats only through the
        # generic extractor; retry once without bypassing any access controls.
        try:
            generic_info = _run_extractor(url, force_generic=True)
            if generic_info and generic_info.get("formats"):
                info = generic_info
                raw_formats = info.get("formats") or []
        except DownloadError:
            pass
    has_drm = bool(info.get("has_drm")) or any(
        item.get("has_drm") for item in raw_formats
    )
    formats = []
    seen_ids = set()

    for item in raw_formats:
        format_id = str(item.get("format_id") or "")
        stream_url = item.get("url")
        if not format_id or not stream_url or item.get("has_drm"):
            continue
        if format_id in seen_ids:
            continue

        vcodec = item.get("vcodec")
        acodec = item.get("acodec")
        has_video = vcodec not in (None, "none")
        has_audio = acodec not in (None, "none")
        if not has_video and not has_audio:
            continue

        height = item.get("height")
        resolution = item.get("resolution")
        if not resolution:
            resolution = f"{height}p" if height else (
                "Audio only" if has_audio and not has_video else "Unknown"
            )

        formats.append(
            {
                "format_id": format_id,
                "ext": item.get("ext"),
                "resolution": resolution,
                "height": height,
                "filesize": item.get("filesize") or item.get("filesize_approx"),
                "vcodec": vcodec,
                "acodec": acodec,
                "has_audio": has_audio,
                "has_video": has_video,
                "protocol": item.get("protocol"),
                "format_note": item.get("format_note"),
                "fps": item.get("fps"),
                "tbr": item.get("tbr"),
            }
        )
        seen_ids.add(format_id)

    if not formats:
        if has_drm:
            raise ExtractionError(
                "This video appears to be DRM-protected or encrypted and cannot be downloaded.",
                "DRM_PROTECTED",
            )
        raise ExtractionError(
            "The source was found, but it did not expose a downloadable audio or video stream.",
            "UNSUPPORTED_STREAM",
        )

    # Present combined formats first, then higher resolutions, while retaining
    # audio-only options for sources that expose them.
    formats.sort(
        key=lambda item: (
            item["has_video"],
            item["has_audio"],
            item["height"] or 0,
            item["filesize"] or 0,
        ),
        reverse=True,
    )

    logger.info(
        "video_extract_success extractor=%s formats=%s",
        info.get("extractor_key") or info.get("extractor") or "unknown",
        len(formats),
    )
    return {
        "id": str(info.get("id") or ""),
        "title": info.get("title") or "Untitled video",
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "website": info.get("extractor_key") or info.get("extractor"),
        "webpage_url": info.get("webpage_url") or url,
        "formats": formats,
    }


async def analyze_public_video(url: str) -> dict:
    await validate_public_url(url)
    return await asyncio.to_thread(_extract, url)


def download_public_video(
    url: str, format_id: str, selected: dict, output_dir: str
) -> str:
    """Download the selected non-DRM format into a temporary directory.

    Network egress restrictions are still required in production to protect
    against redirect-based SSRF and DNS rebinding.
    """
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    is_video = bool(selected.get("has_video"))
    is_audio = bool(selected.get("has_audio"))
    selectors = [format_id]
    if is_video and not is_audio:
        # Keep the chosen video quality exact; only add the best available
        # audio track rather than silently falling back to another resolution.
        selectors = [f"{format_id}+bestaudio", format_id]

    last_error = None
    logger.info(
        "video_download_start extractor=%s format_id=%s",
        selected.get("protocol") or "unknown",
        format_id,
    )
    for selector in selectors:
        options = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "socket_timeout": 20,
            "retries": 1,
            "fragment_retries": 1,
            "max_filesize": 500 * 1024 * 1024,
            "outtmpl": str(output / "videograbber.%(ext)s"),
            "format": selector,
            "restrictfilenames": True,
            "overwrites": False,
        }
        try:
            with YoutubeDL(options) as ydl:
                ydl.extract_info(url, download=True)

            candidates = [
                path
                for path in output.glob("videograbber.*")
                if path.is_file()
                and not path.name.endswith((".part", ".ytdl"))
            ]
            if candidates:
                # Prefer the largest completed output when yt-dlp leaves an
                # intermediate file beside the final merged media.
                result = max(candidates, key=lambda path: path.stat().st_size)
                logger.info("video_download_complete bytes=%s", result.stat().st_size)
                return str(result)
        except DownloadError as exc:
            last_error = exc
            for partial in output.glob("videograbber.*"):
                if partial.is_file():
                    partial.unlink(missing_ok=True)

    if last_error:
        classified = _classify_download_error(last_error)
        logger.warning("video_download_failed code=%s reason=%s", classified.code, _safe_error_summary(last_error))
        raise classified from last_error
    raise ExtractionError(
        "The download did not produce a playable file.",
        "UNSUPPORTED_STREAM",
    )
