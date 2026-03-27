from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
from ultralytics import YOLO

from app.config import settings


@dataclass(frozen=True)
class Detection:
    label: str
    conf: float
    class_id: int
    box_xyxy: Tuple[float, float, float, float]


class YOLODetector:
    """
    YOLOv8 inference for face / eyes / phone.

    NOTE: Your `yolov8.pt` should be trained for these classes (and class ids should
    match `YOLO_*_CLASS_ID` environment variables).
    """

    def __init__(self, model_path: str, conf_thresh: float = 0.25) -> None:
        import os

        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"YOLO model file not found: {model_path}. Put your trained weights in backend/app/models/ (e.g. yolov8.pt)."
            )
        self.model = YOLO(model_path)
        self.conf_thresh = conf_thresh

        self.face_id = settings.YOLO_FACE_CLASS_ID
        self.eye_id = settings.YOLO_EYE_CLASS_ID
        self.phone_id = settings.YOLO_PHONE_CLASS_ID

        # Model outputs a `names` dict mapping class index -> label.
        self._names: Dict[int, str] = getattr(self.model, "names", {}) or {}

    def infer(self, frame_bgr: np.ndarray) -> List[Detection]:
        # ultralytics expects numpy images in BGR (it handles conversion internally)
        results = self.model.predict(frame_bgr, conf=self.conf_thresh, verbose=False)[0]

        detections: List[Detection] = []
        if results.boxes is None or len(results.boxes) == 0:
            return detections

        names = results.names or self._names

        for b in results.boxes:
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            conf = float(b.conf[0].item())
            cls = int(b.cls[0].item())
            if cls not in {self.face_id, self.eye_id, self.phone_id}:
                continue
            label = names.get(cls, str(cls))
            detections.append(
                Detection(
                    label=label,
                    conf=conf,
                    class_id=cls,
                    box_xyxy=(float(x1), float(y1), float(x2), float(y2)),
                )
            )
        return detections

