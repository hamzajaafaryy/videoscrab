from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import analyze as analyze_router
from services import extractor


app = FastAPI()
app.include_router(analyze_router.router, prefix="/api")
client = TestClient(app)


def test_extract_supports_direct_media_url_without_file_extension(monkeypatch):
    def fake_run_extractor(url, force_generic=False):
        return {
            "id": "public-clip",
            "title": "Public clip",
            "direct": True,
            "video_ext": "mp4",
            "formats": [{
                "format_id": "best",
                "ext": "mp4",
                "url": "https://cdn.example/media?id=public-clip",
                "direct": True,
            }],
        }

    monkeypatch.setattr(extractor, "_run_extractor", fake_run_extractor)

    result = extractor._extract("https://cdn.example/media?id=public-clip")

    direct_format = next(item for item in result["formats"] if item["format_id"] == "best")
    assert direct_format["category"] == "raw"
    assert direct_format["has_video"] is True
    assert result["webpage_url"] == "https://cdn.example/media?id=public-clip"


def test_expired_video_links_have_a_clear_error():
    error = extractor._classify_download_error(Exception("HTTP Error 410: Gone"))

    assert error.code == "SOURCE_NOT_FOUND"
    assert "expired" in str(error)


def test_http_403_is_not_assumed_to_be_an_account_restriction():
    error = extractor._classify_download_error(Exception("HTTP Error 403: Forbidden"))

    assert error.code == "SOURCE_ACCESS_DENIED"
    assert "cannot bypass" in str(error)


def test_explicit_login_requirement_remains_restricted():
    error = extractor._classify_download_error(Exception("This private video requires you to sign in"))

    assert error.code == "AUTHENTICATION_REQUIRED"
    assert "requires an account" in str(error)


def test_analyze_endpoint_exposes_source_denial_without_calling_it_an_account_requirement(monkeypatch):
    async def fake_analyze(url):
        raise extractor._classify_download_error(Exception("HTTP Error 403: Forbidden"))

    monkeypatch.setattr(analyze_router, "analyze_public_video", fake_analyze)

    response = client.post("/api/analyze", json={"url": "https://video.example/watch/clip"})

    assert response.status_code == 422
    assert "source refused this request" in response.json()["detail"].lower()
    assert "requires an account" not in response.json()["detail"].lower()
