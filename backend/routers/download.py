import asyncio
import shutil
import secrets
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, HttpUrl
from starlette.background import BackgroundTask

from services.extractor import (
    ExtractionError, UnsafeUrlError, analyze_public_video, download_public_video, safe_filename,
)

router = APIRouter()
TICKET_TTL_SECONDS = 300
_tickets: dict[str, dict] = {}


class PrepareDownloadRequest(BaseModel):
    url: HttpUrl
    format_id: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9:._+-]+$")


async def _expire_ticket(ticket_id: str, folder: str) -> None:
    await asyncio.sleep(TICKET_TTL_SECONDS)
    ticket = _tickets.pop(ticket_id, None)
    if ticket:
        shutil.rmtree(folder, ignore_errors=True)


@router.post("/prepare-download")
async def prepare_download(request: PrepareDownloadRequest):
    url = str(request.url)
    try:
        analysis = await analyze_public_video(url)
        selected = next((item for item in analysis["formats"] if item["format_id"] == request.format_id), None)
        if not selected:
            raise HTTPException(status_code=400, detail="That format is no longer available. Analyze the link again.")
        folder = tempfile.mkdtemp(prefix="videograbber-")
        try:
            file_path = await asyncio.to_thread(
                download_public_video, url, request.format_id,
                {**selected, "formats": analysis["formats"]}, folder,
            )
            path = Path(file_path)
            if not path.is_file():
                raise ExtractionError("The download did not produce a file.")
            filename = safe_filename(analysis.get("title") or "VideoGrabber-download", path.suffix or ".mp4")
            ticket_id = secrets.token_urlsafe(32)
            _tickets[ticket_id] = {
                "path": str(path), "folder": folder, "filename": filename,
                "expires_at": time.monotonic() + TICKET_TTL_SECONDS,
            }
            asyncio.create_task(_expire_ticket(ticket_id, folder))
            return {"ticket_url": f"/api/file/{ticket_id}", "filename": filename, "expires_in": TICKET_TTL_SECONDS}
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
    except HTTPException:
        raise
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Preparing the download failed. Please try another format.")


@router.get("/file/{ticket_id}")
async def download_ticket(ticket_id: str):
    ticket = _tickets.pop(ticket_id, None)
    if not ticket or ticket["expires_at"] < time.monotonic():
        if ticket:
            shutil.rmtree(ticket["folder"], ignore_errors=True)
        raise HTTPException(status_code=404, detail="This download link has expired or has already been used.")
    path = Path(ticket["path"])
    if not path.is_file():
        shutil.rmtree(ticket["folder"], ignore_errors=True)
        raise HTTPException(status_code=404, detail="The prepared file is no longer available.")
    ext = path.suffix.lower()
    media_type = {
        ".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska",
        ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".opus": "audio/ogg",
        ".ogg": "audio/ogg", ".wav": "audio/wav", ".mov": "video/quicktime",
    }.get(ext, "application/octet-stream")
    async def stream_file():
        handle = None
        try:
            handle = path.open("rb")
            while True:
                chunk = await asyncio.to_thread(handle.read, 1024 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            if handle is not None:
                handle.close()
            shutil.rmtree(ticket["folder"], ignore_errors=True)

    headers = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(ticket['filename'])}",
        "Content-Length": str(path.stat().st_size),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    return StreamingResponse(stream_file(), media_type=media_type, headers=headers)


# Compatibility endpoint for clients using the original one-step API.
@router.post("/download")
async def legacy_download(request: PrepareDownloadRequest):
    url = str(request.url)
    try:
        analysis = await analyze_public_video(url)
        selected = next((item for item in analysis["formats"] if item["format_id"] == request.format_id), None)
        if not selected:
            raise HTTPException(status_code=400, detail="That format is no longer available. Analyze the link again.")
        folder = tempfile.mkdtemp(prefix="videograbber-")
        try:
            file_path = await asyncio.to_thread(
                download_public_video, url, request.format_id,
                {**selected, "formats": analysis["formats"]}, folder,
            )
            path = Path(file_path)
            filename = f"videograbber-video{path.suffix or '.mp4'}"
            return FileResponse(
                path, filename=filename, background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True),
                headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
            )
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
    except HTTPException:
        raise
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Download failed. Please try another format.")
