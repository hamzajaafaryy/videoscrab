from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import download as download_router


app = FastAPI()
app.include_router(download_router.router, prefix="/api")
client = TestClient(app)


def test_download_rejects_format_not_returned_by_extractor(monkeypatch):
    async def fake_analyze(url):
        return {"formats": [{"format_id": "18", "has_video": True, "has_audio": True}]}

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Downloader must not run for an unknown format")

    monkeypatch.setattr(download_router, "analyze_public_video", fake_analyze)
    monkeypatch.setattr(download_router, "download_public_video", fail_if_called)

    response = client.post(
        "/api/download",
        json={"url": "https://video.example/watch/1", "format_id": "999"},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "FORMAT_UNAVAILABLE"


def test_download_returns_temporary_file_and_cleans_it(monkeypatch, tmp_path):
    async def fake_analyze(url):
        return {"formats": [{"format_id": "18", "has_video": True, "has_audio": True}]}

    created = {}

    def fake_download(url, format_id, selected, output_dir):
        file_path = Path(output_dir) / "videograbber.mp4"
        file_path.write_bytes(b"test-video-bytes")
        created["directory"] = Path(output_dir)
        return str(file_path)

    monkeypatch.setattr(download_router, "analyze_public_video", fake_analyze)
    monkeypatch.setattr(download_router, "download_public_video", fake_download)

    response = client.post(
        "/api/download",
        json={"url": "https://video.example/watch/1", "format_id": "18"},
    )

    assert response.status_code == 200
    assert response.content == b"test-video-bytes"
    assert "videograbber-video.mp4" in response.headers["content-disposition"]
    assert not created["directory"].exists()


def test_download_rejects_invalid_format_identifier():
    response = client.post(
        "/api/download",
        json={"url": "https://video.example/watch/1", "format_id": "../../etc/passwd"},
    )
    assert response.status_code == 422
