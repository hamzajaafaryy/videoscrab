from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, HttpUrl, Field
from services.extractor import validate_public_url, UnsafeUrlError

router = APIRouter()

class DownloadRequest(BaseModel):
    url: HttpUrl
    format_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9+._-]+$")
    title: str | None = Field(default=None, max_length=300)

@router.post("/download")
async def create_download(request: DownloadRequest):
    try:
        await validate_public_url(str(request.url))
    except UnsafeUrlError:
        raise HTTPException(status_code=400, detail="This video cannot be accessed or downloaded.")
    # Download job orchestration is added in the download-manager phase.
    raise HTTPException(status_code=501, detail="Download job service is not enabled yet.")
