from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def xyxy_to_xywh(x1: float, y1: float, x2: float, y2: float) -> Tuple[float, float, float, float]:
    return x1, y1, (x2 - x1), (y2 - y1)


def xywh_to_xyxy(x: float, y: float, w: float, h: float) -> Tuple[float, float, float, float]:
    return x, y, x + w, y + h


def iou_xyxy(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h

    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)

    denom = area_a + area_b - inter_area
    if denom <= 0:
        return 0.0
    return float(inter_area / denom)


def encode_boxes_for_frontend(
    boxes: List[Dict],
    frame_w: int,
    frame_h: int,
) -> List[Dict]:
    """
    Convert absolute xyxy boxes to normalized coords for the frontend canvas.
    """
    out: List[Dict] = []
    for b in boxes:
        x1, y1, x2, y2 = b["box"]
        out.append(
            {
                "label": b.get("label"),
                "conf": b.get("conf"),
                "track_id": b.get("track_id"),
                "x1": x1 / frame_w,
                "y1": y1 / frame_h,
                "x2": x2 / frame_w,
                "y2": y2 / frame_h,
                "color": b.get("color", "#00ff00"),
            }
        )
    return out


def compute_camera_matrix(frame_w: int, frame_h: int, fov_deg: float = 60.0) -> np.ndarray:
    """
    Simple pinhole camera matrix approximation.
    """
    fov = np.deg2rad(fov_deg)
    focal_length = (frame_w / 2.0) / np.tan(fov / 2.0)
    cx = frame_w / 2.0
    cy = frame_h / 2.0
    return np.array([[focal_length, 0, cx], [0, focal_length, cy], [0, 0, 1]], dtype=np.float64)

