import asyncio
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, HttpUrl
from starlette.background import BackgroundTask

from services.extractor import (
    ExtractionError,
    UnsafeUrlError,
    analyze_public_video,
    download_public_video,
)

router = APIRouter()


class DownloadRequest(BaseModel):
    url: HttpUrl
    format_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9+._-]+$")


@router.post("/download")
async def create_download(request: DownloadRequest):
    url = str(request.url)
    try:
        analysis = await analyze_public_video(url)
        formats = {item["format_id"]: item for item in analysis["formats"]}
        selected = formats.get(request.format_id)
        if not selected:
            raise HTTPException(status_code=400, detail="That format is no longer available. Analyze the link again.")
        if not selected.get("has_video") and not selected.get("has_audio"):
            raise HTTPException(status_code=400, detail="This format is not downloadable.")

        temp_dir = tempfile.mkdtemp(prefix="videograbber-")
        try:
            file_path = await asyncio.to_thread(
                download_public_video, url, request.format_id, selected, temp_dir
            )
        except (ExtractionError, UnsafeUrlError):
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(status_code=422, detail="The selected video format could not be downloaded.")
        except Exception:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(status_code=500, detail="Download failed. Please try another format.")

        path = Path(file_path)
        if not path.is_file():
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(status_code=500, detail="The downloaded file could not be prepared.")
        suffix = path.suffix.lower() or ".mp4"
        safe_name = f"videograbber-video{suffix}"
        media_type = {
            ".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/x-matroska",
            ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".opus": "audio/ogg",
        }.get(suffix, "application/octet-stream")
        return FileResponse(
            path,
            media_type=media_type,
            filename=safe_name,
            background=BackgroundTask(shutil.rmtree, temp_dir, ignore_errors=True),
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )
    except HTTPException:
        raise
    except UnsafeUrlError:
        raise HTTPException(status_code=400, detail="This video cannot be accessed or downloaded.")
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
