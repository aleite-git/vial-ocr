# Vial Number Reader

A web application that reads printed numeric IDs from sample-vial videos using OCR. The system reconstructs full numbers from partial reads across multiple video frames as the vial is rotated.

## Architecture

```
frontend/          React + Vite + TypeScript
backend/           Python FastAPI
  app/
    main.py        API endpoints + timing instrumentation
    video.py       Frame extraction (OpenCV)
    frame_selection.py  Sharpness/brightness scoring + dedup
    roi.py         Two-stage ROI cropping (center + label band)
    ocr.py         PaddleOCR (recognition-only mode)
    merge.py       Partial read merging (overlap-based)
    confidence.py  Confidence scoring
  tests/           Unit tests
```

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Node.js 20+

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

uvicorn app.main:app --reload --port 8000
```

The first request downloads PaddleOCR models (~15MB). Subsequent requests use cached models.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The Vite dev server proxies `/api` requests to the backend.

## Quick Start (Docker)

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- Health check: http://localhost:8000/health

## Usage

### Upload Video
1. Select the "Upload Video" tab
2. Choose or drag-drop an mp4/mov/webm file (max 50MB, 20s)
3. Click "Process Video"
4. View the detected number and confidence score

### Live Camera
1. Select the "Use Camera" tab
2. Click "Start Camera" and allow browser access
3. Place vial in center, click "Start Capture"
4. Slowly rotate the vial to expose the full label
5. Click "Stop Capture"
6. Click "Send for Processing"

## API

### POST /api/process-video
Upload a video file for processing. Returns timing breakdown.

```bash
curl -X POST http://localhost:8000/api/process-video -F "file=@1vial.mp4"
```

Response includes `timings_ms` with per-stage breakdown:
```json
{
  "timings_ms": {
    "frame_extraction": 27,
    "frame_scoring": 19,
    "ocr": 804,
    "merge": 0,
    "confidence": 0,
    "total": 850
  }
}
```

### GET /health
Returns `{"status": "healthy", "mode": "balanced"}`.

## How It Works

1. **Frame extraction** — Samples at 3 fps (configurable), max 20 frames
2. **Frame selection** — Scores by sharpness (Laplacian) + brightness, deduplicates similar frames, keeps 8 best diverse frames
3. **ROI extraction** — Two-stage crop: center crop (70% width, 60% height) then label band (20-80% of center crop)
4. **Preprocessing** — Grayscale, CLAHE contrast enhancement, resize to 64px height
5. **OCR** — PaddleOCR in recognition-only mode (skips text detection since ROI is pre-cropped)
6. **Early stopping** — Stops processing frames once a confident merged result is found
7. **Merging** — Two-pass overlap merge: multi-frame reads first, then single-frame extension
8. **Confidence** — Weighted score from OCR confidence, frame support, and overlap consistency

## Performance

| Scenario | Total time | OCR time |
|----------|-----------|----------|
| Local warm | **850ms** | 804ms |
| Local cold (first request) | 3.5s | 3.2s |
| **Old pipeline (EasyOCR)** | **60+ seconds** | 50+ seconds |

### Key optimizations (v1 to v2)
1. **PaddleOCR with recognition-only mode** (`det=False`). Since the ROI is already cropped to the label, text detection is unnecessary. Recognition alone takes ~30-80ms vs 2-3s for full EasyOCR.
2. **Single preprocessing variant** instead of 2-3 per frame.
3. **Tighter ROI** — two-stage crop feeds OCR a smaller image.
4. **Frame deduplication** — skip near-identical frames.
5. **Early stopping** — stop after 7+ frames when confidence exceeds 0.85.
6. **Timing instrumentation** — every stage is measured and returned in the response.

## Deployment

The application is containerized and can be deployed to any platform that supports Docker containers. Both the backend and frontend have their own `Dockerfile`.

```bash
# Build backend
docker build --platform linux/amd64 -t vial-backend:latest ./backend

# Build frontend (set VITE_API_URL to your backend's public URL)
docker build --platform linux/amd64 \
  --build-arg VITE_API_URL=https://your-backend-url.example.com \
  -t vial-frontend:latest ./frontend
```

**Resource requirements:**
- Backend: 4GB RAM minimum (PaddleOCR model loading)
- Frontend: 512MB RAM

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PROCESSING_MODE` | `balanced` | `fast` or `balanced` preset |
| `FRAME_SAMPLE_FPS` | `3` | Frames per second to extract |
| `MAX_FRAMES_FOR_SCORING` | `20` | Max frames to consider |
| `MAX_FRAMES_FOR_OCR` | `8` | Max frames to OCR |
| `MIN_SHARPNESS_THRESHOLD` | `10.0` | Laplacian variance threshold |
| `FRAME_DIFFERENCE_THRESHOLD` | `0.005` | Pixel diff threshold for dedup |
| `CENTER_CROP_WIDTH_RATIO` | `0.70` | Center crop width |
| `CENTER_CROP_HEIGHT_RATIO` | `0.60` | Center crop height |
| `LABEL_BAND_TOP_RATIO` | `0.20` | Label band top offset |
| `LABEL_BAND_BOTTOM_RATIO` | `0.80` | Label band bottom offset |
| `ENABLE_CLAHE` | `true` | Apply CLAHE contrast enhancement |
| `ENABLE_RESIZE` | `true` | Resize to standard height for OCR |
| `OCR_RESIZE_HEIGHT` | `64` | Target height for OCR input |
| `OCR_CONFIDENCE_THRESHOLD` | `0.3` | Minimum OCR confidence |
| `OCR_WORKERS` | `1` | Thread pool size for OCR |
| `EARLY_STOP_ENABLED` | `true` | Enable early stopping |
| `EARLY_STOP_CONFIDENCE` | `0.85` | Confidence threshold for early stop |
| `EARLY_STOP_MIN_SUPPORT` | `5` | Min partials before early stop |
| `EARLY_STOP_MIN_FRAMES` | `7` | Min frames before early stop |
| `DEBUG_SAVE_FRAMES` | `false` | Save frames for debugging |
| `VITE_API_URL` | `""` | Backend URL for frontend |

## Testing

```bash
cd backend
python -m pytest tests/ -v
```

34 tests covering merge logic, confidence scoring, and text normalization.

## Limitations

- Assumes the vial label contains only numeric characters
- Best results with clear, well-lit videos
- Camera must be relatively stable
- Very small or damaged labels may produce low confidence results

## Future Improvements

- GPU acceleration for OCR (when available)
- Cylindrical unwrapping for better label reconstruction
- Barcode/QR code detection as complement to OCR
- Batch processing for multiple vials
- WebSocket for real-time processing progress

## License

MIT
