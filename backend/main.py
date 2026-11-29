import hmac
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from routers import analyze, download

app = FastAPI(title="VideoGrabber API", version="1.1.0", docs_url=None, redoc_url=None)
origins = [x.strip() for x in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def protect_processing_endpoints(request: Request, call_next):
    protected = request.url.path in {
        "/api/analyze", "/api/download", "/api/prepare-download",
    } or request.url.path.startswith("/api/file/")
    if protected:
        expected = os.getenv("VIDEO_API_TOKEN", "")
        supplied = request.headers.get("Authorization", "")
        if not expected:
            return JSONResponse(
                {"detail": "Video API authentication is not configured."},
                status_code=503,
                headers={"Cache-Control": "no-store"},
            )
        if not hmac.compare_digest(supplied, "Bearer " + expected):
            return JSONResponse(
                {"detail": "Unauthorized."},
                status_code=401,
                headers={"Cache-Control": "no-store"},
            )
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.include_router(analyze.router, prefix="/api")
app.include_router(download.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "videograbber-api"}
