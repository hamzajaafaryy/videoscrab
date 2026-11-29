# VideoGrabber API

The API uses FastAPI and yt-dlp. FFmpeg is required to merge separate video and audio streams; it is installed by the included Dockerfile.

## Local development

Python 3.11+ and FFmpeg are required.

```bash
cd backend
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
export VIDEO_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export ALLOWED_ORIGINS="http://localhost:3000"
uvicorn main:app --host 127.0.0.1 --port 8000
```

Configure the same `VIDEO_API_TOKEN` and `VIDEO_API_URL` in the Next.js server environment. Never expose the token with a `NEXT_PUBLIC_` variable.

## Container

From the repository root:

```bash
docker build -t videograbber-api ./backend
docker run --rm -p 8000:8000 \
  -e VIDEO_API_TOKEN="replace-with-a-long-random-secret" \
  -e ALLOWED_ORIGINS="https://your-real-domain.example" \
  videograbber-api
```

## Production security requirements

- Run the API in a dedicated, isolated container or worker. Configure outbound network policy to block loopback, private, link-local, metadata-service, and other internal destinations, including after redirects and DNS changes. URL validation in the application is defense in depth, not a replacement for network egress controls.
- Put the service behind HTTPS and do not expose it publicly without the shared API token, rate limiting, request timeouts, and abuse monitoring.
- Set a real `ALLOWED_ORIGINS` value and keep the API token server-side only.
- Downloads are limited to 500 MB per file. Temporary download files are removed after the response is completed.
- Do not enable cookies, login sessions, DRM bypass, paywall bypass, or private-video access.

The initial app does not need a relational database. A durable queue or Redis-backed job store can be added if download volume requires it.
