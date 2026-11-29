# VideoGrabber

VideoGrabber is a responsive web application for analyzing supported public video URLs and preparing downloads of content the user is authorized to save.

## Stack
- Next.js App Router + TypeScript
- FastAPI + yt-dlp
- FFmpeg (installed in the backend Docker image for compatible audio/video merging)
- Temporary server-side download files with automatic cleanup after the response

## Local development

### Frontend
```bash
npm install
cp .env.example .env.local
npm run dev
```
Set `VIDEO_API_URL=http://127.0.0.1:8000` in `.env.local`.

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
On Windows activate with `.venv\\Scripts\\activate`.

## Environment
- `NEXT_PUBLIC_SITE_URL`: canonical public website origin.
- `VIDEO_API_URL`: private server-side FastAPI origin. Never expose it using a `NEXT_PUBLIC_` variable.
- `ALLOWED_ORIGINS`: comma-separated frontend origins.

## Security and legal boundaries
Only analyze and download publicly accessible content that the user is authorized to save. This project does not implement DRM, authentication, paywall, or access-control circumvention. Private and non-public IP destinations are rejected before extraction. Deploy the API behind HTTPS, a restrictive egress firewall, request rate limits, per-job timeouts, storage quotas, and automatic temporary-file cleanup. For hardened production SSRF protection, run extraction in an isolated worker/container with network egress allowlisting; DNS validation alone is not a complete defense against DNS rebinding or extractor-followed redirects.

## SEO
The app includes metadata, canonical URL, Open Graph and Twitter cards, WebApplication JSON-LD, robots.txt, and sitemap.xml. Replace the example canonical origin with the production domain before launch.

## Current implementation status
- Phase 1: Website foundation, responsive landing UI, theme and technical SEO.
- Phase 2: URL validation and extraction endpoint scaffold.
- Download job lifecycle, persistent queue, background processing, status polling, cancellation, signed file delivery, and FFmpeg merging are separate implementation phases and are not represented as complete here.

## Deployment
Deploy the Next.js frontend to Vercel or another Node.js host. Deploy FastAPI separately to a Python host/container with yt-dlp and FFmpeg installed. Configure `VIDEO_API_URL` as a server-only environment variable and set `ALLOWED_ORIGINS` to the frontend origin. Do not deploy the API as a Vercel Edge Function; extraction requires a persistent worker/runtime suitable for subprocesses and temporary files.
