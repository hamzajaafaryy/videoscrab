import asyncio
import socket
import pytest
from services.extractor import validate_public_url, UnsafeUrlError

def test_rejects_localhost():
    with pytest.raises(UnsafeUrlError):
        asyncio.run(validate_public_url("http://localhost/video.mp4"))

def test_rejects_private_ip():
    with pytest.raises(UnsafeUrlError):
        asyncio.run(validate_public_url("http://192.168.1.10/video.mp4"))

def test_rejects_non_http_scheme():
    with pytest.raises(UnsafeUrlError):
        asyncio.run(validate_public_url("file:///etc/passwd"))

def test_rejects_dns_resolving_to_private_ip(monkeypatch):
    def fake_getaddrinfo(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]
    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    with pytest.raises(UnsafeUrlError):
        asyncio.run(validate_public_url("https://public-example.test/video"))
