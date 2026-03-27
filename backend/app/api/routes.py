from __future__ import annotations

import cv2
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from ultralytics import YOLO

from app.db.database import fetch_incidents

router = APIRouter(prefix="/api")

# -------------------------------
# Health Check
# -------------------------------


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# -------------------------------
# Fetch Incidents
# -------------------------------
@router.get("/incidents")
async def get_incidents(request: Request, limit: int = 100) -> dict:
    items = fetch_incidents(limit=limit)
    return {"items": items}


# -------------------------------
# MJPEG Video Streaming + YOLO
# -------------------------------
@router.get("/video/mjpeg")
def video_feed():
    model = YOLO("yolov8n.pt")  # auto downloads first time

    def gen_frames():
        cap = cv2.VideoCapture(0)

        if not cap.isOpened():
            print("❌ Camera failed")
            return

        while True:
            success, frame = cap.read()
            if not success:
                continue

            # Resize for performance
            frame = cv2.resize(frame, (640, 480))

            # ---------------- YOLO Inference ----------------
            results = model(frame)
            annotated_frame = results[0].plot()

            # ---------------- Behavior Detection ----------------
            for box in results[0].boxes:
                cls = int(box.cls[0])

                # Person (Driver)
                if cls == 0:
                    cv2.putText(
                        annotated_frame,
                        "Driver Detected",
                        (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (0, 255, 0),
                        2
                    )

                # Mobile Phone
                if cls == 67:
                    cv2.putText(
                        annotated_frame,
                        "⚠️ Phone Usage!",
                        (20, 80),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (0, 0, 255),
                        2
                    )

            # ---------------- Encode Frame ----------------
            ret, buffer = cv2.imencode('.jpg', annotated_frame)
            if not ret:
                continue

            frame_bytes = buffer.tobytes()

            yield (
                b'--frame\r\n'
                b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n'
            )

        cap.release()

    return StreamingResponse(
        gen_frames(),
        media_type='multipart/x-mixed-replace; boundary=frame'
    )
