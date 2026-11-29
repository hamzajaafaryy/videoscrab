from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl
from services.extractor import (
    ExtractionError,
    UnsafeUrlError,
    analyze_public_video,
)

router = APIRouter()


class AnalyzeRequest(BaseModel):
    url: HttpUrl


@router.post("/analyze")
async def analyze(request: AnalyzeRequest):
    try:
        return await analyze_public_video(str(request.url))
    except UnsafeUrlError:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_VIDEO_URL",
                "message": "Only public HTTP and HTTPS video URLs are supported.",
            },
        )
    except ExtractionError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": exc.code, "message": str(exc)},
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "EXTRACTOR_ERROR",
                "message": "Video analysis failed unexpectedly. Please try again.",
            },
        )
