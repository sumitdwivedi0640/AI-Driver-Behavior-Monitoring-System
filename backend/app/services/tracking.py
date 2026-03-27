from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from deep_sort_realtime.deepsort_tracker import DeepSort


@dataclass(frozen=True)
class Track:
    track_id: int
    box_xyxy: Tuple[float, float, float, float]
    confirmed: bool


class FaceTracker:
    """
    DeepSORT tracker, typically used for the driver's face track.
    """

    def __init__(self) -> None:
        self.tracker = DeepSort(
            max_age=30,
            n_init=3,
            max_cosine_distance=0.2,
            nn_budget=None,
        )

    def update(self, frame_bgr: np.ndarray, face_boxes: List[Tuple[Tuple[float, float, float, float], float]]) -> List[Track]:
        """
        face_boxes: list of ((x1,y1,x2,y2), conf)
        """
        detections = []
        for (x1, y1, x2, y2), conf in face_boxes:
            w = max(0.0, x2 - x1)
            h = max(0.0, y2 - y1)
            detections.append([[x1, y1, w, h], conf, 0])  # class_id=0 (face)

        tracks = self.tracker.update_tracks(detections, frame=frame_bgr)

        out: List[Track] = []
        for t in tracks:
            if t is None:
                continue
            ltrb = t.to_ltrb()  # [l, t, r, b]
            out.append(
                Track(
                    track_id=int(t.track_id),
                    box_xyxy=(float(ltrb[0]), float(ltrb[1]), float(ltrb[2]), float(ltrb[3])),
                    confirmed=bool(t.is_confirmed()),
                )
            )
        return out

