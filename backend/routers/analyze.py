from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl, Field
from services.extractor import analyze_public_video, UnsafeUrlError, ExtractionError

router = APIRouter()

class AnalyzeRequest(BaseModel):
    url: HttpUrl

@router.post("/analyze")
async def analyze(request: AnalyzeRequest):
    try:
        return await analyze_public_video(str(request.url))
    except UnsafeUrlError:
        raise HTTPException(status_code=400, detail="This video cannot be accessed or downloaded.")
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=500, detail="Video analysis failed. Please try again.")
