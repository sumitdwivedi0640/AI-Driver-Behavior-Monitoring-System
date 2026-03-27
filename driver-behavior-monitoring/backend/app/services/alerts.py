from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from app.config import settings
from app.db.database import insert_incident


class AlertManager:
    """
    Converts behavior flags into time-cooled real-time alerts and incident logs.
    """

    def __init__(self) -> None:
        self._last_alert_ts: Dict[Tuple[Optional[int], str], float] = {}
        self._prev_flags: Dict[Optional[int], Dict[str, bool]] = {}

    def _maybe_alert(
        self,
        *,
        track_id: Optional[int],
        event_type: str,
        severity: str,
        message: str,
        details: Dict[str, Any],
        now: float,
        safety_score: int,
    ) -> Optional[Dict[str, Any]]:
        key = (track_id, event_type)
        last = self._last_alert_ts.get(key, 0.0)
        if now - last < settings.ALERT_COOLDOWN_SECONDS:
            return None
        self._last_alert_ts[key] = now

        incident_id = insert_incident(
            event_type=event_type,
            severity=severity,
            track_id=track_id,
            safety_score=int(safety_score),
            details=details,
        )

        return {
            "incident_id": incident_id,
            "created_at": time.time(),
            "event_type": event_type,
            "severity": severity,
            "track_id": track_id,
            "message": message,
            "details": details,
        }

    def evaluate(self, *, driver_score: int, tracks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        tracks: output from BehaviorAnalyzer per-track state dicts.
        """
        now = time.monotonic()
        alerts: List[Dict[str, Any]] = []

        for t in tracks:
            track_id = t.get("track_id")
            flags = {
                "drowsy": bool(t.get("drowsy")),
                "yawn": bool(t.get("yawn")),
                "distraction": bool(t.get("distraction")),
                "phone_active": bool(t.get("phone_active")),
                "lstm_unsafe": bool(t.get("lstm_unsafe")),
                "fatigue_alert": bool(t.get("fatigue_alert")),
            }

            prev = self._prev_flags.get(track_id, {})

            def became_true(name: str) -> bool:
                return flags[name] and not prev.get(name, False)

            self._prev_flags[track_id] = flags

            if became_true("drowsy"):
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="DROWSINESS_EAR",
                    severity="unsafe",
                    message="Drowsiness detected: eyes appear closed.",
                    details={"ear": t.get("ear")},
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

            if became_true("yawn"):
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="YAWNING_MAR",
                    severity="unsafe",
                    message="Yawning detected: potential fatigue.",
                    details={"mar": t.get("mar")},
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

            # Phone is a major distraction risk.
            if became_true("phone_active"):
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="PHONE_DISTRACTION",
                    severity="unsafe",
                    message="Mobile phone usage detected.",
                    details={"phone_iou_max": t.get("phone_iou_max")},
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

            if became_true("distraction"):
                head = t.get("head_pose") or {}
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="HEAD_POSE_DISTRACTION",
                    severity="unsafe",
                    message="Driver distraction detected: head pose deviates from forward.",
                    details={"head_pose": head},
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

            if became_true("lstm_unsafe"):
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="LSTM_SEQUENCE_UNSAFE",
                    severity="unsafe",
                    message="Temporal sequence risk detected (LSTM).",
                    details={"lstm_risk": t.get("lstm_risk"), "lstm_risk_prob": t.get("lstm_risk_prob")},
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

            if became_true("fatigue_alert"):
                a = self._maybe_alert(
                    track_id=track_id,
                    event_type="FATIGUE_ALERT",
                    severity="unsafe",
                    message="Fatigue alert: sustained drowsiness/distraction risk detected.",
                    details={
                        "fatigue_score": t.get("fatigue_score"),
                        "ear": t.get("ear"),
                        "left_ear": t.get("left_ear"),
                        "right_ear": t.get("right_ear"),
                        "mar": t.get("mar"),
                        "lstm_risk": t.get("lstm_risk"),
                    },
                    now=now,
                    safety_score=driver_score,
                )
                if a:
                    alerts.append(a)

        return alerts

