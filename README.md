# AI-based Driver Behavior Monitoring System

Full-stack, real-time driver safety monitoring using:
- YOLOv8 (driver face, eyes, and mobile phone detection)
- EAR (Eye Aspect Ratio) + yawn detection
- Head pose estimation (distraction detection)
- DeepSORT tracking + temporal behavior analysis
- Real-time alerts via WebSockets + UI notifications
- Incident logging in SQLite

## Quick start (local)

### 1) Prerequisites
- Python 3.10+
- Node.js 18+
- A YOLOv8 weights file for your custom classes (face/eyes/phone).

### 2) Backend
```powershell
cd "d:\MACHINE LEARNING PROJECTS\AI-based Driver Behavior Monitoring System\driver-behavior-monitoring\backend"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

#### Optional: Enable LSTM sequence scoring
LSTM requires TensorFlow:
```powershell
pip install -r requirements-lstm.txt
```
Then ensure `LSTM_ENABLED=true` (default in `.env`) and provide `backend/app/models/lstm_model.h5`.

### 3) Frontend
```powershell
cd "d:\MACHINE LEARNING PROJECTS\AI-based Driver Behavior Monitoring System\driver-behavior-monitoring\frontend"
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

Open the frontend URL shown in the terminal (usually `http://localhost:5173`).

## Notes on YOLO classes

This project expects your YOLO model to output class ids that map to:
- `face`
- `eye`
- `phone`

Set these in `.env` (or environment variables):
- `YOLO_FACE_CLASS_ID`
- `YOLO_EYE_CLASS_ID`
- `YOLO_PHONE_CLASS_ID`

## Video input

The React dashboard captures frames from the browser camera and sends them to the backend via WebSocket.

For production deployments, you can also use the backend MJPEG endpoint (`/api/video/mjpeg`) with a configured `VIDEO_SOURCE`.

## Docker / production

See `deployment/docker-compose.yml` and `deployment/nginx.conf`.

