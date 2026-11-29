from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import download as download_router
from services import extractor

app = FastAPI()
app.include_router(download_router.router, prefix="/api")
client = TestClient(app)


def test_direct_mp4_is_detected_and_gets_audio_presets(monkeypatch):
    class FakeYoutubeDL:
        def __init__(self, options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {
                "id": "direct-1",
                "title": "Direct MP4",
                "video_ext": "mp4",
                "audio_ext": "m4a",
                "formats": [{
                    "format_id": "direct",
                    "url": "https://cdn.example/video.mp4",
                    "direct": True,
                    "ext": "mp4",
                    "vcodec": None,
                    "acodec": None,
                    "height": 1080,
                }],
            }

    monkeypatch.setattr(extractor, "YoutubeDL", FakeYoutubeDL)
    result = extractor._extract("https://cdn.example/video.mp4")
    raw = next(item for item in result["formats"] if item["format_id"] == "direct")
    ids = {item["format_id"] for item in result["formats"]}

    assert raw["has_video"] is True
    assert raw["has_audio"] is True
    assert raw["category"] == "raw"
    assert "preset:best_mp4" in ids
    assert "preset:audio_mp3" in ids
    assert "preset:audio_m4a" in ids


def test_prepared_download_ticket_streams_once_and_cleans_folder(monkeypatch):
    async def fake_analyze(url):
        return {
            "title": "My Test Video",
            "formats": [{
                "format_id": "preset:best_mp4", "category": "video", "has_video": True,
                "has_audio": True, "ext": "mp4", "requires_merge": True,
            }],
        }

    created = {}

    def fake_download(url, format_id, selected, output_dir):
        path = Path(output_dir) / "source.mp4"
        path.write_bytes(b"ready-to-play-video")
        created["folder"] = Path(output_dir)
        return str(path)

    monkeypatch.setattr(download_router, "analyze_public_video", fake_analyze)
    monkeypatch.setattr(download_router, "download_public_video", fake_download)

    prepared = client.post(
        "/api/prepare-download",
        json={"url": "https://video.example/watch/1", "format_id": "preset:best_mp4"},
    )
    assert prepared.status_code == 200
    payload = prepared.json()
    assert payload["filename"] == "My-Test-Video.mp4"
    assert payload["expires_in"] == 300

    downloaded = client.get(payload["ticket_url"])
    assert downloaded.status_code == 200
    assert downloaded.content == b"ready-to-play-video"
    assert "attachment" in downloaded.headers["content-disposition"]
    assert not created["folder"].exists()

    reused = client.get(payload["ticket_url"])
    assert reused.status_code == 404
