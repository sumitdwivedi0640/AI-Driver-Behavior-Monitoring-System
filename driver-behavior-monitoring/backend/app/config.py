from __future__ import annotations

import os
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralized configuration for backend services.
    Values can be overridden via environment variables.
    """

    # Load environment overrides from project root `.env` by default.
    _DEFAULT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
    model_config = SettingsConfigDict(env_file=_DEFAULT_ENV_FILE, extra="ignore")

    # --- Paths ---
    BASE_DIR: Path = Path(__file__).resolve().parents[2]
    YOLO_MODEL_PATH: Path = BASE_DIR / "app" / "models" / "yolov8.pt"
    LSTM_MODEL_PATH: Path = BASE_DIR / "app" / "models" / "lstm_model.h5"
    DB_PATH: Path = BASE_DIR / "app" / "db" / "incidents.db"

    # --- YOLO class ids (configure for your trained model) ---
    YOLO_FACE_CLASS_ID: int = int(os.getenv("YOLO_FACE_CLASS_ID", "0"))
    YOLO_EYE_CLASS_ID: int = int(os.getenv("YOLO_EYE_CLASS_ID", "1"))
    YOLO_PHONE_CLASS_ID: int = int(os.getenv("YOLO_PHONE_CLASS_ID", "2"))

    # --- Video processing ---
    WS_MAX_FRAME_BYTES: int = 1_500_000  # ~1.5MB JPEG guardrail
    WEBSOCKET_ACCEPT_ORIGINS: List[str] = ["http://localhost:5173"]

    # Limit processing load per connection (fps). Browser client attempts to meet this.
    TARGET_PROCESS_FPS: float = 10.0
    VIDEO_SOURCE: str = os.getenv("VIDEO_SOURCE", "0")  # webcam index or RTSP/URL

    # --- Drowsiness detection (EAR) ---
    EAR_THRESHOLD: float = 0.21
    EAR_CONSECUTIVE_FRAMES: int = 15  # ~1.5s at 10 FPS

    # --- Yawn detection (MAR) ---
    MAR_THRESHOLD: float = 0.60
    MAR_CONSECUTIVE_FRAMES: int = 15

    # --- Head pose distraction detection ---
    YAW_ABS_THRESHOLD_DEG: float = 20.0
    PITCH_ABS_THRESHOLD_DEG: float = 15.0
    ROLL_ABS_THRESHOLD_DEG: float = 15.0
    DISTRACTION_CONSECUTIVE_FRAMES: int = 10

    # --- Phone usage ---
    PHONE_FACE_IOU_THRESHOLD: float = 0.10
    PHONE_CONSECUTIVE_FRAMES: int = 10

    # --- Driver safety scoring ---
    SAFETY_SCORE_START: int = 100
    SAFETY_SCORE_DECAY_PER_UNSAFE_EVENT: int = 10
    SAFETY_SCORE_RECOVERY_PER_SECOND: int = 1
    SAFETY_SCORE_FLOOR: int = 0

    # --- Alerting ---
    ALERT_COOLDOWN_SECONDS: int = 3

    # --- LSTM-based sequence scoring (optional) ---
    # If `lstm_model.h5` exists and TensorFlow is installed, risk scoring becomes active.
    LSTM_ENABLED: bool = os.getenv("LSTM_ENABLED", "true").lower() in {"1", "true", "yes", "y"}
    LSTM_RISK_THRESHOLD: float = 0.60  # probability threshold (0..1)
    LSTM_UNSAFE_PENALTY: int = 20
    # Fallback values used when the model input shape isn't available.
    LSTM_SEQ_LEN: int = 50
    LSTM_FEATURE_DIM: int = 7

    # --- Fatigue alert system ---
    FATIGUE_CONSECUTIVE_FRAMES: int = 15
    FATIGUE_LSTM_BOOST_THRESHOLD: float = 0.70
    FATIGUE_SCORE_WEIGHT_DROWSY: int = 40
    FATIGUE_SCORE_WEIGHT_YAWN: int = 25
    FATIGUE_SCORE_WEIGHT_HEAD_DISTRACTION: int = 20
    FATIGUE_SCORE_WEIGHT_PHONE: int = 20
    FATIGUE_SCORE_WEIGHT_LSTM: int = 30


settings = Settings()

