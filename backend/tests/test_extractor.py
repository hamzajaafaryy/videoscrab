from services import extractor


class FakeYoutubeDL:
    def __init__(self, options):
        self.options = options

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def extract_info(self, url, download=False):
        return {
            "id": "sample",
            "title": "Sample video",
            "extractor_key": "Generic",
            "webpage_url": url,
            "formats": [
                {
                    "format_id": "hls-720",
                    "url": "https://cdn.example/video.m3u8",
                    "ext": "mp4",
                    "height": 720,
                    "vcodec": "avc1",
                    "acodec": "none",
                    "protocol": "m3u8_native",
                },
                {
                    "format_id": "dash-1080",
                    "url": "https://cdn.example/video.mpd",
                    "ext": "mp4",
                    "height": 1080,
                    "vcodec": "avc1",
                    "acodec": "none",
                    "protocol": "http_dash_segments",
                },
                {
                    "format_id": "audio",
                    "url": "https://cdn.example/audio.m4a",
                    "ext": "m4a",
                    "vcodec": "none",
                    "acodec": "mp4a",
                },
                {
                    "format_id": "drm",
                    "url": "https://cdn.example/protected",
                    "ext": "mp4",
                    "height": 2160,
                    "vcodec": "avc1",
                    "acodec": "none",
                    "has_drm": True,
                },
            ],
        }


def test_extractor_keeps_supported_hls_dash_and_audio_formats(monkeypatch):
    monkeypatch.setattr(extractor, "YoutubeDL", FakeYoutubeDL)

    result = extractor._extract("https://video.example/watch/1")

    assert [item["format_id"] for item in result["formats"]] == [
        "dash-1080",
        "hls-720",
        "audio",
    ]
    assert result["formats"][0]["protocol"] == "http_dash_segments"
    assert result["formats"][1]["protocol"] == "m3u8_native"
    assert all(item["format_id"] != "drm" for item in result["formats"])


def test_extractor_error_classifier_distinguishes_drm_auth_and_network():
    assert extractor._classify_download_error(Exception("Widevine DRM protected")).code == "DRM_PROTECTED"
    assert extractor._classify_download_error(Exception("Login required")).code == "AUTHENTICATION_REQUIRED"
    assert extractor._classify_download_error(Exception("Connection timed out")).code == "NETWORK_ERROR"


def test_extractor_reports_drm_when_only_drm_formats_exist(monkeypatch):
    class DrmOnlyYoutubeDL(FakeYoutubeDL):
        def extract_info(self, url, download=False):
            return {
                "id": "protected",
                "has_drm": True,
                "formats": [
                    {
                        "format_id": "protected",
                        "url": "https://cdn.example/protected",
                        "has_drm": True,
                        "vcodec": "avc1",
                        "acodec": "none",
                    }
                ],
            }

    monkeypatch.setattr(extractor, "YoutubeDL", DrmOnlyYoutubeDL)

    try:
        extractor._extract("https://video.example/watch/1")
    except extractor.ExtractionError as exc:
        assert exc.code == "DRM_PROTECTED"
    else:
        raise AssertionError("Expected DRM-protected media to be rejected")

def test_extractor_uses_generic_fallback_for_unsupported_primary(monkeypatch):
    from yt_dlp.utils import DownloadError

    calls = []

    class FallbackYoutubeDL:
        def __init__(self, options):
            self.generic = bool(options.get("force_generic_extractor"))
            calls.append(self.generic)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            if not self.generic:
                raise DownloadError("Unsupported URL")
            return {
                "id": "direct",
                "title": "Direct sample",
                "extractor_key": "Generic",
                "formats": [
                    {
                        "format_id": "mp4-720",
                        "url": "https://cdn.example/sample.mp4",
                        "ext": "mp4",
                        "height": 720,
                        "vcodec": "avc1",
                        "acodec": "mp4a",
                        "protocol": "https",
                    }
                ],
            }

    monkeypatch.setattr(extractor, "YoutubeDL", FallbackYoutubeDL)

    result = extractor._extract("https://video.example/sample")

    assert calls == [False, True]
    assert result["formats"][0]["format_id"] == "mp4-720"
