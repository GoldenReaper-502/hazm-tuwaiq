"""تقييم وزن YOLO مدرّب على مجموعة الاختبار أو التحقق.

مثال:
    python -m backend.ml.evaluate --model artifacts/training/ppe-v1/weights/best.pt
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "data" / "ppe-v1" / "data.yaml"
LOGGER = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="تقييم وزن PPE مدرّب.")
    parser.add_argument(
        "--model", type=Path, required=True, help="مسار وزن best.pt المعتمد."
    )
    parser.add_argument(
        "--data", type=Path, default=DEFAULT_DATASET, help="مسار ملف data.yaml"
    )
    parser.add_argument(
        "--split", choices=["val", "test"], default="test", help="القسم المراد تقييمه."
    )
    parser.add_argument("--imgsz", type=int, default=640, help="حجم الصور عند التقييم.")
    parser.add_argument("--device", default="0", help="0 لبطاقة CUDA أو cpu أو mps.")
    parser.add_argument("--batch", type=int, default=16, help="حجم الدفعة للتقييم.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="مسار JSON لنتائج التقييم؛ الافتراضي بجانب الوزن.",
    )
    return parser.parse_args()


def serialize_metrics(metrics: Any) -> dict[str, Any]:
    results_dict = getattr(metrics, "results_dict", {}) or {}
    return {
        key: float(value) if isinstance(value, (int, float)) else str(value)
        for key, value in results_dict.items()
    }


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    model_path = args.model.expanduser().resolve()
    data_path = args.data.expanduser().resolve()
    if not model_path.is_file():
        raise FileNotFoundError(f"لم يُعثر على وزن النموذج: {model_path}")
    if not data_path.is_file():
        raise FileNotFoundError(f"لم يُعثر على ملف البيانات: {data_path}")

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "مكتبة ultralytics غير مثبّتة. نفّذ: pip install -r backend/requirements-dev.txt"
        ) from exc

    model = YOLO(str(model_path))
    metrics = model.val(
        data=str(data_path),
        split=args.split,
        imgsz=args.imgsz,
        device=args.device,
        batch=args.batch,
        plots=True,
    )

    report = {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "model": str(model_path),
        "dataset": str(data_path),
        "split": args.split,
        "metrics": serialize_metrics(metrics),
    }
    output_path = (
        (args.output or model_path.parent / "evaluation.json").expanduser().resolve()
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    LOGGER.info("اكتمل التقييم. التقرير: %s", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
