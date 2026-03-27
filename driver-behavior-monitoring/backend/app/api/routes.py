from __future__ import annotations

import threading
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import settings
from app.utils.video_stream import VideoCaptureSource

from app.db.database import fetch_incidents


router = APIRouter(prefix="/api")


@router.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@router.get("/incidents")
async def get_incidents(request: Request, limit: int = 100) -> dict:
    # Limit is capped in DB layer to prevent abuse.
    items = fetch_incidents(limit=limit)
    return {"items": items}


@router.get("/detection/latest")
async def get_latest_detection(request: Request) -> dict:
    latest = getattr(request.app.state, "latest_detection", None)
    return {"latest": latest}


@router.get("/video/mjpeg")
async def mjpeg_video(request: Request) -> StreamingResponse:
    """
    Server-side MJPEG stream from `VIDEO_SOURCE`.
    This endpoint overlays YOLO face/eye/phone detections for demo purposes.
    """

    def gen():
        # Lazy init pipeline.
        from app.services.detection import YOLODetector
        import mediapipe as mp
        from playsound import playsound

        if not hasattr(request.app.state, "detector"):
            request.app.state.detector = YOLODetector(str(settings.YOLO_MODEL_PATH))

        detector = request.app.state.detector
        src = VideoCaptureSource(settings.VIDEO_SOURCE)
        frames_gen = src.frames()
        mp_face_mesh = mp.solutions.face_mesh
        face_mesh = mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        # Eye landmarks for EAR.
        left_eye = [33, 160, 158, 133, 153, 144]
        right_eye = [362, 385, 387, 263, 373, 380]

        eye_threshold = settings.EAR_THRESHOLD
        drowsy_frames = settings.EAR_CONSECUTIVE_FRAMES
        sleepy_frames = max(settings.EAR_CONSECUTIVE_FRAMES * 2, 30)
        closed_counter = 0

        sounds_dir = settings.BASE_DIR / "sounds"
        alert_sound = sounds_dir / "alert.wav"
        warning_sound = sounds_dir / "warning.wav"

        last_phone_alert_ts = 0.0
        last_drowsy_alert_ts = 0.0
        last_sleepy_alert_ts = 0.0
        alert_cooldown = 2.0

        def play_alert(sound_path: Path) -> None:
            if not sound_path.exists():
                return
            threading.Thread(target=playsound, args=(str(sound_path),), daemon=True).start()

        def eye_aspect_ratio(landmarks: np.ndarray, eye_indices: list[int]) -> float:
            p1 = landmarks[eye_indices[0]]
            p2 = landmarks[eye_indices[1]]
            p3 = landmarks[eye_indices[2]]
            p4 = landmarks[eye_indices[3]]
            p5 = landmarks[eye_indices[4]]
            p6 = landmarks[eye_indices[5]]

            vertical = np.linalg.norm(p2 - p6) + np.linalg.norm(p3 - p5)
            horizontal = max(1e-6, np.linalg.norm(p1 - p4))
            return float(vertical / (2.0 * horizontal))

        boundary = "frame"
        # StreamingResponse expects the generator to yield full multipart chunks.
        while True:
            frame_bytes = next(frames_gen)
            arr = cv2.imdecode(np.frombuffer(frame_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
            if arr is None:
                continue
            frame = arr
            yolo_dets = detector.infer(frame)
            now = time.monotonic()
            phone_detected = False
            for d in yolo_dets:
                x1, y1, x2, y2 = map(int, d.box_xyxy)
                if d.class_id == settings.YOLO_FACE_CLASS_ID:
                    color = (0, 255, 0)
                elif d.class_id == settings.YOLO_EYE_CLASS_ID:
                    color = (0, 255, 255)
                else:
                    color = (0, 0, 255)
                    if d.class_id == settings.YOLO_PHONE_CLASS_ID:
                        phone_detected = True
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(
                    frame,
                    f"{d.label} {d.conf:.2f}",
                    (x1, max(0, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    1,
                    cv2.LINE_AA,
                )

            if phone_detected:
                cv2.putText(frame, "Phone detected!", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
                if now - last_phone_alert_ts >= alert_cooldown:
                    play_alert(alert_sound)
                    last_phone_alert_ts = now

            # Drowsiness detection via MediaPipe EAR.
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mesh_res = face_mesh.process(rgb)
            if mesh_res.multi_face_landmarks:
                h, w, _ = frame.shape
                face_landmarks = mesh_res.multi_face_landmarks[0]
                landmarks = []
                for lm in face_landmarks.landmark:
                    landmarks.append([int(lm.x * w), int(lm.y * h)])
                landmarks_np = np.array(landmarks, dtype=np.float32)

                left_ear = eye_aspect_ratio(landmarks_np, left_eye)
                right_ear = eye_aspect_ratio(landmarks_np, right_eye)
                ear = (left_ear + right_ear) / 2.0

                cv2.putText(frame, f"EAR: {ear:.2f}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

                if ear < eye_threshold:
                    closed_counter += 1
                else:
                    closed_counter = 0

                if closed_counter >= drowsy_frames:
                    cv2.putText(frame, "Wake up!", (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 140, 255), 2)
                    if now - last_drowsy_alert_ts >= alert_cooldown:
                        play_alert(warning_sound)
                        last_drowsy_alert_ts = now

                if closed_counter >= sleepy_frames:
                    cv2.putText(frame, "Danger!", (20, 160), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)
                    if now - last_sleepy_alert_ts >= alert_cooldown:
                        play_alert(warning_sound)
                        last_sleepy_alert_ts = now

            ok, jpeg = cv2.imencode(".jpg", frame)
            if not ok:
                continue
            jpg_bytes = jpeg.tobytes()
            yield (
                b"--" + boundary.encode() + b"\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + jpg_bytes + b"\r\n"
            )

    return StreamingResponse(
        gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )

