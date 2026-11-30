# VideoGrabber

VideoGrabber is a Next.js frontend with a FastAPI + yt-dlp extraction service for publicly accessible video URLs users are authorized to save. It accepts supported video pages and direct media links, including common MP4/WebM/MOV files and HLS/DASH streams; compatibility varies by source.

## Stack
- Next.js App Router + TypeScript
- FastAPI + yt-dlp
- FFmpeg for MP4 remux/recode and MP3/M4A audio conversion
- Short-lived, single-use download tickets backed by temporary server-side files

## Local development

### Frontend
```bash
npm install
cp .env.example .env.local
npm run dev
```
Set `VIDEO_API_URL=http://127.0.0.1:8000` and `VIDEO_API_TOKEN` in `.env.local`.

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
VIDEO_API_TOKEN=replace-with-a-long-random-secret ALLOWED_ORIGINS=http://localhost:3000 uvicorn main:app --reload --port 8000
```
On Windows activate with `.venv\\Scripts\\activate`.

## Environment
- `NEXT_PUBLIC_SITE_URL`: canonical public website origin.
- `VIDEO_API_URL`: private server-side FastAPI origin. Never expose it using a `NEXT_PUBLIC_` variable.
- `VIDEO_API_TOKEN`: same long random secret on the frontend host and backend. Never expose it to the browser.
- `ALLOWED_ORIGINS`: comma-separated frontend origins.

## Download flow
1. `POST /api/analyze` validates a public HTTP(S) URL and returns video metadata, curated video/audio presets, and raw non-DRM streams. The extractor supports compatible video pages and direct media URLs, including URLs whose media type is reported by the source rather than encoded in the filename.
2. `POST /api/prepare-download` validates the selected format and prepares the output in an isolated temporary directory.
3. The API returns a short-lived single-use `ticket_url` and the sanitized output filename.
4. `GET /api/file/{ticket_id}` streams the file and removes its temporary directory when the transfer ends. Unclaimed tickets expire after five minutes.
5. The original `POST /api/download` endpoint remains as a compatibility route; the frontend uses the ticket flow.

The backend ticket registry and temporary files are local to one FastAPI process/container. Run one backend replica with one Uvicorn worker unless the ticket registry and file storage are moved to shared Redis/object storage. The Dockerfile installs FFmpeg and Deno (used by yt-dlp for supported YouTube player challenges).

## Security and legal boundaries
Only analyze and download publicly accessible content that the user is authorized to save. The service does not bypass DRM, authentication, paywalls, private settings, or other access controls. URL validation permits HTTP/HTTPS only, rejects embedded credentials, resolves DNS, and blocks non-global IPv4/IPv6 addresses. Production still requires restrictive network egress controls because redirects and DNS rebinding can bypass preflight-only validation. Deploy behind HTTPS with request rate limits, per-job timeouts, storage quotas, and automatic temporary-file cleanup.

## SEO
The app includes metadata, canonical URL, Open Graph and Twitter cards, WebApplication JSON-LD, robots.txt, and sitemap.xml. Replace the example canonical origin with the production domain before launch.

## Deployment
The repository includes a Vercel Services configuration for the Next.js frontend and Dockerized FastAPI backend. In Vercel, keep the project Framework Preset set to **Services** and add `VIDEO_API_TOKEN` as a sensitive environment variable for Preview and Production; the same secret must be available to both services. The frontend service receives `VIDEO_API_URL` automatically from the private backend service binding. For non-Vercel hosting, set `VIDEO_API_URL` manually as a server-only variable. The backend container requires FFmpeg, Deno, writable temporary storage, and one active FastAPI process for the in-memory ticket registry.
