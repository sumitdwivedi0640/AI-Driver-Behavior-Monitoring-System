from __future__ import annotations

import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Tuple

import cv2
import numpy as np
import mediapipe as mp

from app.config import settings
from app.services.detection import Detection
from app.services.sequence_lstm import SequenceRiskScorer
from app.services.tracking import Track
from app.utils.helpers import compute_camera_matrix, iou_xyxy


@dataclass(frozen=True)
class HeadPose:
    yaw_deg: float
    pitch_deg: float
    roll_deg: float


@dataclass
class TrackTemporalState:
    ear_closed_frames: int = 0
    mar_open_frames: int = 0
    distraction_frames: int = 0
    phone_consecutive_frames: int = 0
    safety_score: int = settings.SAFETY_SCORE_START
    last_update_ts: float = 0.0
    lstm_risk_prob: float = 0.0
    lstm_risk_percent: float = 0.0
    lstm_unsafe: bool = False
    fatigue_frames: int = 0
    fatigue_score: int = 0
    fatigue_alert: bool = False
    # Rolling per-frame feature vectors for the sequence model.
    sequence_features: Deque[np.ndarray] = field(default_factory=deque)


class FaceLandmarks:
    """
    Mediapipe face mesh wrapper to compute EAR (eyes) + MAR (mouth) + head pose.
    """

    def __init__(self) -> None:
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def _to_pixel(self, landmark, w: int, h: int) -> Tuple[float, float]:
        return float(landmark.x * w), float(landmark.y * h)

    def _safe_get(self, lm, idx: int) -> Any:
        try:
            return lm[idx]
        except Exception:
            return None

    def compute_metrics(self, frame_bgr: np.ndarray) -> Optional[Dict[str, Any]]:
        """
        Returns metrics for the first face:
        - ear (float)
        - mar (float)
        - head_pose (HeadPose)
        - bbox_xyxy of landmarks (x1,y1,x2,y2)
        """
        h, w = frame_bgr.shape[:2]
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        res = self.face_mesh.process(frame_rgb)
        if not res.multi_face_landmarks:
            return None

        lm = res.multi_face_landmarks[0].landmark

        # Mediapipe FaceMesh indices (common sets used for EAR/MAR examples).
        left_eye = [33, 160, 158, 133, 153, 144]
        right_eye = [362, 385, 387, 263, 373, 380]

        # Mouth aspect ratio (outer mouth corners + inner vertical gap)
        mouth_top = 13
        mouth_bottom = 14
        mouth_left = 78
        mouth_right = 308

        # --- EAR ---
        def dist(i: int, j: int) -> float:
            a = lm[i]
            b = lm[j]
            px1, py1 = self._to_pixel(a, w, h)
            px2, py2 = self._to_pixel(b, w, h)
            return float(np.hypot(px1 - px2, py1 - py2))

        # left EAR
        p1, p2, p3, p4, p5, p6 = left_eye
        ear_left = (dist(p2, p6) + dist(p3, p5)) / (2.0 * max(1e-6, dist(p1, p4)))

        # right EAR
        p1, p2, p3, p4, p5, p6 = right_eye
        ear_right = (dist(p2, p6) + dist(p3, p5)) / (2.0 * max(1e-6, dist(p1, p4)))

        ear = float((ear_left + ear_right) / 2.0)
        eyes_closed = bool(ear < settings.EAR_THRESHOLD)

        # --- MAR ---
        mt = lm[mouth_top]
        mb = lm[mouth_bottom]
        ml = lm[mouth_left]
        mr = lm[mouth_right]
        mx_top, my_top = self._to_pixel(mt, w, h)
        mx_bot, my_bot = self._to_pixel(mb, w, h)
        mx_l, my_l = self._to_pixel(ml, w, h)
        mx_r, my_r = self._to_pixel(mr, w, h)

        vertical = float(np.hypot(mx_top - mx_bot, my_top - my_bot))
        horizontal = float(np.hypot(mx_l - mx_r, my_l - my_r))
        mar = float(vertical / max(1e-6, horizontal))

        # --- Head pose ---
        # 2D image points
        image_points = []
        model_points = []

        def add_point(model_xyz, lm_idx: int):
            pt = lm[lm_idx]
            x2d, y2d = self._to_pixel(pt, w, h)
            model_points.append(model_xyz)
            image_points.append([x2d, y2d])

        # Nose tip, chin, left eye corner, right eye corner, left mouth, right mouth
        add_point([0.0, 0.0, 0.0], 1)
        add_point([0.0, -330.0, -65.0], 152)
        add_point([-225.0, 170.0, -135.0], 33)
        add_point([225.0, 170.0, -135.0], 263)
        add_point([-150.0, -150.0, -125.0], 61)
        add_point([150.0, -150.0, -125.0], 291)

        model_points_np = np.array(model_points, dtype=np.float64)
        image_points_np = np.array(image_points, dtype=np.float64)

        cam_matrix = compute_camera_matrix(w, h, fov_deg=60.0)
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        ok, rvec, tvec = cv2.solvePnP(
            model_points_np,
            image_points_np,
            cam_matrix,
            dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not ok:
            head_pose = HeadPose(0.0, 0.0, 0.0)
        else:
            rmat, _ = cv2.Rodrigues(rvec)
            # Euler angles
            pitch = np.arctan2(-rmat[2, 0], np.sqrt(rmat[2, 1] ** 2 + rmat[2, 2] ** 2))
            yaw = np.arctan2(rmat[1, 0], rmat[0, 0])
            roll = np.arctan2(rmat[2, 1], rmat[2, 2])
            head_pose = HeadPose(
                yaw_deg=float(np.degrees(yaw)),
                pitch_deg=float(np.degrees(pitch)),
                roll_deg=float(np.degrees(roll)),
            )

        xs = [pt.x for pt in lm]
        ys = [pt.y for pt in lm]
        x1 = float(min(xs) * w)
        y1 = float(min(ys) * h)
        x2 = float(max(xs) * w)
        y2 = float(max(ys) * h)

        return {
            "ear": ear,
            "left_ear": float(ear_left),
            "right_ear": float(ear_right),
            "eyes_closed": eyes_closed,
            "mar": mar,
            "head_pose": head_pose,
            "landmarks_bbox_xyxy": (x1, y1, x2, y2),
        }


class BehaviorAnalyzer:
    """
    Stateful behavior inference:
    - drowsiness: EAR < threshold for consecutive frames
    - yawn: MAR > threshold for consecutive frames
    - distraction: head pose angles beyond thresholds for consecutive frames
    - phone usage: YOLO phone bbox overlapping face bbox for consecutive frames
    - sequence analysis / LSTM: for now implemented as temporal logic + rolling score
    """

    def __init__(self) -> None:
        self.landmarks = FaceLandmarks()
        self._state: Dict[int, TrackTemporalState] = defaultdict(TrackTemporalState)
        self.sequence_scorer = SequenceRiskScorer()

    def analyze(
        self,
        *,
        frame_bgr: np.ndarray,
        yolo_detections: List[Detection],
        tracks: List[Track],
    ) -> Dict[str, Any]:
        now = time.monotonic()

        phone_dets = [d for d in yolo_detections if d.class_id == settings.YOLO_PHONE_CLASS_ID]
        face_dets = [d for d in yolo_detections if d.class_id == settings.YOLO_FACE_CLASS_ID]

        # Compute face mesh metrics once; then map to the most overlapping track bbox.
        metrics = self.landmarks.compute_metrics(frame_bgr)
        assigned_track_id: Optional[int] = None
        assigned = {}
        if metrics is not None and tracks:
            lm_bbox = metrics["landmarks_bbox_xyxy"]
            best_iou = -1.0
            best_id = None
            for t in tracks:
                tiou = iou_xyxy(lm_bbox, t.box_xyxy)
                if tiou > best_iou:
                    best_iou = tiou
                    best_id = t.track_id
            if best_id is not None:
                assigned_track_id = best_id
                assigned = metrics

        # If landmarks failed, we still can compute phone overlap and fallback safety score.
        per_track: List[Dict[str, Any]] = []

        for t in tracks:
            st = self._state[t.track_id]
            if st.last_update_ts == 0.0:
                st.last_update_ts = now

            dt = max(0.0, now - st.last_update_ts)
            st.last_update_ts = now

            ear = assigned["ear"] if assigned_track_id == t.track_id else None
            left_ear = assigned.get("left_ear") if assigned_track_id == t.track_id else None
            right_ear = assigned.get("right_ear") if assigned_track_id == t.track_id else None
            eyes_closed = bool(assigned.get("eyes_closed")) if assigned_track_id == t.track_id else False
            mar = assigned["mar"] if assigned_track_id == t.track_id else None
            head_pose = assigned["head_pose"] if assigned_track_id == t.track_id else None

            # Update drowsiness counters
            if ear is not None:
                if ear < settings.EAR_THRESHOLD:
                    st.ear_closed_frames += 1
                else:
                    st.ear_closed_frames = 0

            # Update yawn counters
            if mar is not None:
                if mar > settings.MAR_THRESHOLD:
                    st.mar_open_frames += 1
                else:
                    st.mar_open_frames = 0

            drowsy = bool(st.ear_closed_frames >= settings.EAR_CONSECUTIVE_FRAMES)
            yawn = bool(st.mar_open_frames >= settings.MAR_CONSECUTIVE_FRAMES)

            # Update distraction counters
            distraction = False
            if head_pose is not None:
                unsafe_angles = (
                    abs(head_pose.yaw_deg) > settings.YAW_ABS_THRESHOLD_DEG
                    or abs(head_pose.pitch_deg) > settings.PITCH_ABS_THRESHOLD_DEG
                    or abs(head_pose.roll_deg) > settings.ROLL_ABS_THRESHOLD_DEG
                )
                if unsafe_angles:
                    st.distraction_frames += 1
                else:
                    st.distraction_frames = 0
                distraction = bool(st.distraction_frames >= settings.DISTRACTION_CONSECUTIVE_FRAMES)

            # Phone usage overlap + consecutive frames
            phone_active = False
            face_bbox = t.box_xyxy
            phone_iou_max = 0.0
            for p in phone_dets:
                phone_iou_max = max(phone_iou_max, iou_xyxy(face_bbox, p.box_xyxy))
            if phone_iou_max >= settings.PHONE_FACE_IOU_THRESHOLD:
                st.phone_consecutive_frames += 1
            else:
                st.phone_consecutive_frames = 0
            phone_active = bool(st.phone_consecutive_frames >= settings.PHONE_CONSECUTIVE_FRAMES)

            # LSTM sequence scoring (optional). We build a rolling feature window per track.
            lstm_risk_prob = 0.0
            lstm_risk_percent = 0.0
            lstm_unsafe = False
            if self.sequence_scorer.enabled:
                # Update rolling window.
                fv = self.sequence_scorer.build_feature_vector(
                    ear=ear,
                    mar=mar,
                    head_pose=head_pose,
                    drowsy=drowsy,
                    yawn=yawn,
                    distraction=distraction,
                    phone_active=phone_active,
                )
                st.sequence_features.append(fv)
                # Keep only what we need for prediction.
                while len(st.sequence_features) > self.sequence_scorer.seq_len:
                    st.sequence_features.popleft()

                lstm_risk_prob, lstm_risk_percent = self.sequence_scorer.predict_risk(st.sequence_features)
                st.lstm_risk_prob = lstm_risk_prob
                st.lstm_risk_percent = lstm_risk_percent
                st.lstm_unsafe = bool(lstm_risk_prob >= settings.LSTM_RISK_THRESHOLD)
                lstm_unsafe = st.lstm_unsafe

            # Fatigue alert system: separate from generic unsafe alerts.
            fatigue_score = 0
            fatigue_score += settings.FATIGUE_SCORE_WEIGHT_DROWSY if drowsy else 0
            fatigue_score += settings.FATIGUE_SCORE_WEIGHT_YAWN if yawn else 0
            fatigue_score += settings.FATIGUE_SCORE_WEIGHT_HEAD_DISTRACTION if distraction else 0
            fatigue_score += settings.FATIGUE_SCORE_WEIGHT_PHONE if phone_active else 0
            fatigue_score += settings.FATIGUE_SCORE_WEIGHT_LSTM if (lstm_risk_prob >= settings.FATIGUE_LSTM_BOOST_THRESHOLD) else 0
            fatigue_score = int(min(100, fatigue_score))
            st.fatigue_score = fatigue_score

            if fatigue_score >= 50:
                st.fatigue_frames += 1
            else:
                st.fatigue_frames = 0
            st.fatigue_alert = bool(st.fatigue_frames >= settings.FATIGUE_CONSECUTIVE_FRAMES)

            # Sequence logic / safety score
            unsafe_event = drowsy or yawn or distraction or phone_active or lstm_unsafe
            if unsafe_event:
                # Penalize once per frame for each active behavior.
                penalties = int(drowsy) + int(yawn) + int(distraction) + int(phone_active)
                if lstm_unsafe:
                    penalties += 1
                penalties = max(1, penalties)
                st.safety_score = max(settings.SAFETY_SCORE_FLOOR, st.safety_score - penalties * settings.SAFETY_SCORE_DECAY_PER_UNSAFE_EVENT)
            else:
                # Recover gradually when safe.
                recover = int(settings.SAFETY_SCORE_RECOVERY_PER_SECOND * dt)
                st.safety_score = min(100, st.safety_score + recover)

            per_track.append(
                {
                    "track_id": t.track_id,
                    "ear": ear,
                    "left_ear": left_ear,
                    "right_ear": right_ear,
                    "eyes_closed": eyes_closed,
                    "mar": mar,
                    "head_pose": {
                        "yaw_deg": getattr(head_pose, "yaw_deg", None),
                        "pitch_deg": getattr(head_pose, "pitch_deg", None),
                        "roll_deg": getattr(head_pose, "roll_deg", None),
                    }
                    if head_pose is not None
                    else None,
                    "drowsy": drowsy,
                    "yawn": yawn,
                    "distraction": distraction,
                    "phone_active": phone_active,
                    "phone_iou_max": phone_iou_max,
                    "lstm_risk_prob": st.lstm_risk_prob,
                    "lstm_risk": st.lstm_risk_percent,
                    "lstm_unsafe": st.lstm_unsafe,
                    "fatigue_score": st.fatigue_score,
                    "fatigue_alert": st.fatigue_alert,
                    "safety_score": st.safety_score,
                }
            )

        # Choose a single "driver" safety score (best-effort: highest track score).
        if per_track:
            driver_score = min([x["safety_score"] for x in per_track])
            fatigue_score = max([int(x.get("fatigue_score", 0)) for x in per_track])
            active_flags = {
                "drowsy": any(bool(x.get("drowsy")) for x in per_track),
                "yawn": any(bool(x.get("yawn")) for x in per_track),
                "distraction": any(bool(x.get("distraction")) for x in per_track),
                "phone_active": any(bool(x.get("phone_active")) for x in per_track),
                "lstm_unsafe": any(bool(x.get("lstm_unsafe")) for x in per_track),
                "fatigue_alert": any(bool(x.get("fatigue_alert")) for x in per_track),
            }
        else:
            driver_score = settings.SAFETY_SCORE_START
            fatigue_score = 0
            active_flags = {
                "drowsy": False,
                "yawn": False,
                "distraction": False,
                "phone_active": False,
                "lstm_unsafe": False,
                "fatigue_alert": False,
            }

        return {
            "driver_score": driver_score,
            "fatigue_score": fatigue_score,
            "score_breakdown": {
                "driver_score": driver_score,
                "fatigue_score": fatigue_score,
                "active_flags": active_flags,
            },
            "tracks": per_track,
            "metrics_available": metrics is not None,
        }

