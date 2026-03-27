from __future__ import annotations

import os
from functools import lru_cache
from typing import Deque, Optional, Tuple

import numpy as np

from app.config import settings


def _clamp01(x: float) -> float:
    return float(max(0.0, min(1.0, x)))


@lru_cache(maxsize=4)
def _load_lstm_model_cached(model_path: str):
    """
    Loads a Keras LSTM model once per distinct path.

    If TensorFlow isn't installed or the file is missing, returns None.
    """
    if not settings.LSTM_ENABLED:
        return None
    if not os.path.exists(model_path):
        return None

    try:
        from tensorflow.keras.models import load_model  # type: ignore

        return load_model(model_path)
    except Exception:
        return None


class SequenceRiskScorer:
    """
    LSTM risk scorer for driver behavior sequences.

    Expected model input shape: (batch, seq_len, feature_dim).
    The feature vector is built from:
    - ear, mar, yaw/pitch/roll, drowsy, yawn, distraction, phone_active (normalized/padded)
    """

    def __init__(self) -> None:
        self.model = _load_lstm_model_cached(str(settings.LSTM_MODEL_PATH))
        self.enabled = self.model is not None

        # Infer shapes from model if possible.
        self.seq_len = settings.LSTM_SEQ_LEN
        self.feature_dim = settings.LSTM_FEATURE_DIM

        if self.enabled:
            try:
                # Keras input_shape: (None, seq_len, feature_dim)
                input_shape = self.model.input_shape
                if isinstance(input_shape, (list, tuple)) and len(input_shape) >= 3:
                    inferred_seq = input_shape[1]
                    inferred_feat = input_shape[2]
                    if inferred_seq is not None:
                        self.seq_len = int(inferred_seq)
                    if inferred_feat is not None:
                        self.feature_dim = int(inferred_feat)
            except Exception:
                # Keep fallback defaults.
                pass

    def build_feature_vector(
        self,
        *,
        ear: Optional[float],
        mar: Optional[float],
        head_pose,
        drowsy: bool,
        yawn: bool,
        distraction: bool,
        phone_active: bool,
    ) -> np.ndarray:
        """
        Produces a feature vector of length `feature_dim` by truncating/padding.
        """
        ear_val = float(ear) if ear is not None else 0.0
        mar_val = float(mar) if mar is not None else 0.0

        yaw = float(getattr(head_pose, "yaw_deg", 0.0)) if head_pose is not None else 0.0
        pitch = float(getattr(head_pose, "pitch_deg", 0.0)) if head_pose is not None else 0.0
        roll = float(getattr(head_pose, "roll_deg", 0.0)) if head_pose is not None else 0.0

        # Normalize heuristically to [0,1] to stabilize training/inference.
        # These ranges should roughly match your training data.
        ear_norm = _clamp01((ear_val - 0.05) / 0.30)
        mar_norm = _clamp01((mar_val - 0.30) / 1.00)
        yaw_norm = _clamp01(abs(yaw) / 90.0)
        pitch_norm = _clamp01(abs(pitch) / 45.0)
        roll_norm = _clamp01(abs(roll) / 45.0)

        vec = np.array(
            [
                ear_norm,
                mar_norm,
                yaw_norm,
                pitch_norm,
                roll_norm,
                float(drowsy),
                float(yawn),
                float(distraction),
                float(phone_active),
            ],
            dtype=np.float32,
        )

        # Ensure dimension matches model expectation.
        if vec.shape[0] == self.feature_dim:
            return vec
        if vec.shape[0] > self.feature_dim:
            return vec[: self.feature_dim]

        # Pad with zeros if feature_dim is larger than our vector.
        out = np.zeros((self.feature_dim,), dtype=np.float32)
        out[: vec.shape[0]] = vec
        return out

    def predict_risk(
        self,
        sequence: Deque[np.ndarray],
    ) -> Tuple[float, float]:
        """
        Returns (risk_prob, risk_percent).
        If model is disabled or sequence is too short, returns (0.0, 0.0).
        """
        if not self.enabled:
            return 0.0, 0.0
        if len(sequence) < self.seq_len:
            return 0.0, 0.0

        seq = list(sequence)[-self.seq_len :]
        x = np.stack(seq, axis=0)  # (seq_len, feature_dim)
        x = x[None, ...]  # (1, seq_len, feature_dim)

        try:
            pred = self.model.predict(x, verbose=0)
            arr = np.asarray(pred)

            # Flatten predictions.
            arr = arr.squeeze()
            if arr.ndim == 0:
                raw = float(arr)
            else:
                # If model outputs [safe, unsafe] probabilities/logits, take max of the last element.
                raw = float(np.max(arr))

            # Convert to probability.
            # If already in [0,1], keep; otherwise apply sigmoid.
            if 0.0 <= raw <= 1.0:
                risk_prob = raw
            else:
                risk_prob = float(1.0 / (1.0 + np.exp(-raw)))

            risk_prob = _clamp01(risk_prob)
            return risk_prob, risk_prob * 100.0
        except Exception:
            return 0.0, 0.0

