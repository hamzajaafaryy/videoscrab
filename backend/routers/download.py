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
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "FORMAT_UNAVAILABLE",
                    "message": "That format is no longer available. Analyze the link again.",
                },
            )
        if not selected.get("has_video") and not selected.get("has_audio"):
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "UNSUPPORTED_STREAM",
                    "message": "This format does not contain a downloadable audio or video stream.",
                },
            )

        temp_dir = tempfile.mkdtemp(prefix="videograbber-")
        try:
            file_path = await asyncio.to_thread(
                download_public_video, url, request.format_id, selected, temp_dir
            )
        except (ExtractionError, UnsafeUrlError) as exc:
            shutil.rmtree(temp_dir, ignore_errors=True)
            if isinstance(exc, UnsafeUrlError):
                raise HTTPException(
                    status_code=400,
                    detail={"code": exc.code, "message": "This video URL is not allowed."},
                )
            raise HTTPException(
                status_code=422,
                detail={"code": exc.code, "message": str(exc)},
            )
        except Exception:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DOWNLOAD_ERROR",
                    "message": "The download failed unexpectedly. Please try another format.",
                },
            )

        path = Path(file_path)
        if not path.is_file() or path.stat().st_size == 0:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DOWNLOAD_ERROR",
                    "message": "The download did not produce a valid media file.",
                },
            )

        suffix = path.suffix.lower() or ".bin"
        safe_name = f"videograbber-video{suffix}"
        media_type = {
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".mkv": "video/x-matroska",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".opus": "audio/ogg",
            ".ogg": "audio/ogg",
            ".wav": "audio/wav",
        }.get(suffix, "application/octet-stream")
        return FileResponse(
            path,
            media_type=media_type,
            filename=safe_name,
            background=BackgroundTask(shutil.rmtree, temp_dir, ignore_errors=True),
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )
    except HTTPException:
        raise
    except UnsafeUrlError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": exc.code, "message": "This video URL is not allowed."},
        )
    except ExtractionError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": exc.code, "message": str(exc)},
        )
