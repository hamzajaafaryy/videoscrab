from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import analyze, download
import os

app = FastAPI(title="VideoGrabber API", version="1.0.0", docs_url=None, redoc_url=None)
origins = [x.strip() for x in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

app.include_router(analyze.router, prefix="/api")
app.include_router(download.router, prefix="/api")

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "videograbber-api"}
