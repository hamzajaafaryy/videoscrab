# VideoGrabber API

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Activate the environment, then:
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Set `ALLOWED_ORIGINS` to the exact deployed frontend origin. Run extraction in a dedicated, isolated worker/container with outbound network controls. The API must not be exposed directly to arbitrary clients without rate limiting and abuse protection.
