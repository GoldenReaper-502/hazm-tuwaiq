"""جسر الاستدلال للنموذج البصري النشط.

لا يرجع هذا المكوّن كشفاً اصطناعياً في الإنتاج. عند غياب الوزن أو تعذر تحميله
يُعاد خطأ واضح حتى لا تُفسَّر بيانات وهمية على أنها نتيجة سلامة حقيقية.
يمكن تفعيل محاكاة التطوير صراحةً عبر ALLOW_MOCK_INFERENCE=true فقط.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from threading import Lock
from typing import Any

LOGGER = logging.getLogger(__name__)
_MODEL: Any | None = None
_MODEL_ERROR: str | None = None
_MODEL_LOCK = Lock()


class ModelUnavailableError(RuntimeError):
    """يرفع عندما لا يتوافر وزن صالح لخدمة الاستدلال."""


class ModelInferenceError(RuntimeError):
    """يرفع عندما تكون الصورة غير صالحة أو يتعذر تنفيذ الاستدلال."""


def _mock_enabled() -> bool:
    return os.getenv("ALLOW_MOCK_INFERENCE", "false").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _model_name() -> str:
    return os.getenv("YOLO_MODEL", "artifacts/models/ppe-v1.pt").strip()


def _requires_local_model() -> bool:
    return os.getenv("REQUIRE_LOCAL_MODEL", "true").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _device() -> str:
    return os.getenv("TORCH_DEVICE", "cpu").strip()


def _load_yolo() -> Any | None:
    """يحمّل وزن YOLO مرة واحدة ويحفظ سبب الفشل لتشخيصه لاحقاً."""
    global _MODEL, _MODEL_ERROR
    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        if _MODEL_ERROR:
            return None

        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover - يتوقف على البيئة
            _MODEL_ERROR = f"Ultralytics is unavailable: {exc}"
            return None

        model_path = Path(_model_name()).expanduser()
        if _requires_local_model() and not model_path.is_file():
            _MODEL_ERROR = (
                f"Approved local model checkpoint not found: {model_path}. "
                "Set YOLO_MODEL to a trained checkpoint or set REQUIRE_LOCAL_MODEL=false for development only."
            )
            return None

        try:
            model = YOLO(str(model_path) if model_path.is_file() else _model_name())
            try:
                model.to(_device())
            except (RuntimeError, ValueError) as exc:
                # يترك Ultralytics يختار الجهاز إن لم يكن الجهاز المعيّن صالحاً.
                LOGGER.warning("Unable to move vision model to %s: %s", _device(), exc)
            _MODEL = model
            _MODEL_ERROR = None
        except (
            Exception
        ) as exc:  # noqa: BLE001  # pragma: no cover - يتوقف على الوزن والشبكة
            _MODEL_ERROR = f"Unable to load model '{_model_name()}': {exc}"
            _MODEL = None

    return _MODEL


def init_model() -> Any | None:
    """نقطة التهيئة التي يستدعيها FastAPI وقت بدء التشغيل."""
    return _load_yolo()


def get_model_status() -> dict[str, Any]:
    """يرجع حالة النموذج من دون كشف بيانات حساسة أو محاولة استدلال."""
    model = _load_yolo()
    return {
        "available": model is not None,
        "model": _model_name(),
        "device": _device(),
        "allow_mock_inference": _mock_enabled(),
        "require_local_model": _requires_local_model(),
        "error": _MODEL_ERROR,
    }


def _decode_image(frame_bytes: bytes) -> Any:
    if not isinstance(frame_bytes, (bytes, bytearray)) or not frame_bytes:
        raise ModelInferenceError("The image payload is empty or invalid.")

    try:
        import cv2
        import numpy as np
    except ImportError as exc:  # pragma: no cover - يتوقف على البيئة
        raise ModelUnavailableError(
            "OpenCV and NumPy are required for inference."
        ) from exc

    image = cv2.imdecode(np.frombuffer(frame_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ModelInferenceError("The image payload could not be decoded.")
    return image


def _boxes_from_result(result: Any) -> list[dict[str, Any]]:
    boxes = getattr(result, "boxes", None)
    if boxes is None or len(boxes) == 0:
        return []

    names = getattr(result, "names", {}) or {}
    coordinates = boxes.xyxy.cpu().tolist()
    confidences = boxes.conf.cpu().tolist()
    class_ids = boxes.cls.cpu().tolist()

    objects: list[dict[str, Any]] = []
    for coords, confidence, class_id in zip(coordinates, confidences, class_ids):
        if len(coords) != 4:
            continue
        class_index = int(class_id)
        label = (
            names.get(class_index, str(class_index))
            if isinstance(names, dict)
            else str(class_index)
        )
        x1, y1, x2, y2 = (float(value) for value in coords)
        objects.append(
            {
                "class": label,
                "confidence": float(confidence),
                "bbox": [x1, y1, x2, y2],
                "box": [x1, y1, x2, y2],
            }
        )
    return objects


def _development_mock(timestamp: str) -> dict[str, Any]:
    """محاكاة ثابتة وواضحة، مسموح بها فقط عندما يفعّلها المطور صراحةً."""
    return {
        "model": "development-mock",
        "model_version": "development-mock",
        "timestamp": timestamp,
        "objects": [],
        "is_mock": True,
        "available": False,
        "raw": {"warning": "Mock inference is enabled for development only."},
    }


def detect_frame(frame_bytes: bytes, conf_thresh: float = 0.25) -> dict[str, Any]:
    """يشغّل الاستدلال على صورة مشفرة إلى bytes ويعيد نتائج YOLO الموثقة."""
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    image = _decode_image(frame_bytes)
    model = _load_yolo()

    if model is None:
        if _mock_enabled():
            return _development_mock(timestamp)
        raise ModelUnavailableError(_MODEL_ERROR or "The vision model is unavailable.")

    try:
        results = model.predict(
            source=image, conf=conf_thresh, imgsz=640, verbose=False
        )
    except Exception as exc:
        raise ModelInferenceError(f"Vision inference failed: {exc}") from exc

    objects: list[dict[str, Any]] = []
    for result in results:
        objects.extend(_boxes_from_result(result))

    return {
        "model": _model_name(),
        "model_version": os.getenv("MODEL_VERSION", "unversioned"),
        "timestamp": timestamp,
        "objects": objects,
        "is_mock": False,
        "available": True,
        "raw": None,
    }
