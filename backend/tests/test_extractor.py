from services import extractor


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
