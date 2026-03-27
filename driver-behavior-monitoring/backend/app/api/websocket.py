from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings
from app.services.alerts import AlertManager
from app.services.behavior import BehaviorAnalyzer
from app.services.detection import YOLODetector
from app.services.tracking import FaceTracker, Track
from app.utils.helpers import encode_boxes_for_frontend, iou_xyxy


router = APIRouter()


def _decode_jpeg_bytes(jpeg_bytes: bytes) -> Optional[np.ndarray]:
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return frame


def _pick_track_id_for_face(*, face_box: tuple, tracks: List[Track]) -> Optional[int]:
    best_iou = -1.0
    best_id: Optional[int] = None
    for t in tracks:
        tiou = iou_xyxy(face_box, t.box_xyxy)
        if tiou > best_iou:
            best_iou = tiou
            best_id = t.track_id
    return best_id


@router.websocket("/ws/detect")
async def websocket_detect(ws: WebSocket) -> None:
    await ws.accept()

    # Lazy init shared heavy objects (YOLO weights). Stateful trackers/behavior analyzers
    # must be per-connection to avoid mixing sessions.
    init_lock: asyncio.Lock = getattr(ws.app.state, "init_lock", asyncio.Lock())
    ws.app.state.init_lock = init_lock

    frame_id = 0

    async with init_lock:
        if not hasattr(ws.app.state, "detector"):
            ws.app.state.detector = YOLODetector(str(settings.YOLO_MODEL_PATH))

    payload_latest: Dict[str, Any] = {}

    # Per-connection state
    tracker: FaceTracker = FaceTracker()
    behavior: BehaviorAnalyzer = BehaviorAnalyzer()
    alert_manager: AlertManager = AlertManager()

    try:
        while True:
            jpeg_bytes = await ws.receive_bytes()
            if len(jpeg_bytes) > settings.WS_MAX_FRAME_BYTES:
                continue

            frame_id += 1
            ts = time.time()

            frame = await asyncio.to_thread(_decode_jpeg_bytes, jpeg_bytes)
            if frame is None:
                payload_latest = {
                    "type": "detection",
                    "frame_id": frame_id,
                    "ts": ts,
                    "boxes": [],
                    "tracks": [],
                    "alerts": [],
                    "driver_score": 0,
                }
                await ws.send_json(payload_latest)
                continue

            detector: YOLODetector = ws.app.state.detector

            # YOLO
            yolo_detections = await asyncio.to_thread(detector.infer, frame)

            # DeepSORT uses face detections only.
            face_boxes = [((d.box_xyxy[0], d.box_xyxy[1], d.box_xyxy[2], d.box_xyxy[3]), d.conf) for d in yolo_detections if d.class_id == settings.YOLO_FACE_CLASS_ID]

            tracks = await asyncio.to_thread(tracker.update, frame, face_boxes)

            behavior_out = await asyncio.to_thread(behavior.analyze, frame_bgr=frame, yolo_detections=yolo_detections, tracks=tracks)

            driver_score = int(behavior_out.get("driver_score", settings.SAFETY_SCORE_START))
            alert_payloads = alert_manager.evaluate(driver_score=driver_score, tracks=behavior_out.get("tracks", []))

            # Frontend overlays: normalized boxes for face/eyes/phone.
            h, w = frame.shape[:2]
            boxes_for_frontend: List[Dict[str, Any]] = []

            face_dets = [d for d in yolo_detections if d.class_id == settings.YOLO_FACE_CLASS_ID]
            face_box_to_track = {
                d.box_xyxy: _pick_track_id_for_face(face_box=d.box_xyxy, tracks=tracks) for d in face_dets
            }

            for d in yolo_detections:
                if d.class_id == settings.YOLO_FACE_CLASS_ID:
                    track_id = face_box_to_track.get(d.box_xyxy)
                    color = "#00ff00"
                elif d.class_id == settings.YOLO_EYE_CLASS_ID:
                    track_id = None
                    color = "#ffff00"
                else:
                    track_id = None
                    color = "#ff3300"

                boxes_for_frontend.append(
                    {
                        "label": d.label,
                        "conf": d.conf,
                        "track_id": track_id,
                        "box": d.box_xyxy,
                        "color": color,
                    }
                )

            payload_latest = {
                "type": "detection",
                "frame_id": frame_id,
                "ts": ts,
                "boxes": encode_boxes_for_frontend(boxes_for_frontend, frame_w=w, frame_h=h),
                "tracks": behavior_out.get("tracks", []),
                "alerts": alert_payloads,
                "driver_score": driver_score,
                "fatigue_score": int(behavior_out.get("fatigue_score", 0)),
                "score_breakdown": behavior_out.get("score_breakdown", {}),
            }

            # Best-effort latest for REST consumers.
            try:
                ws.app.state.latest_detection = payload_latest  # type: ignore[attr-defined]
            except Exception:
                pass

            await ws.send_json(payload_latest)
    except WebSocketDisconnect:
        return

