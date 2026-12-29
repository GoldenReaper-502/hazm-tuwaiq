"""CLI لتدريب نموذج PPE مخصص باستخدام Ultralytics YOLO.

مثال:
    python -m backend.ml.train --data data/ppe-v1/data.yaml --epochs 100 --device 0

لا تحفظ بيانات الموقع أو أوزان النموذج داخل Git. احفظها في مساحة تخزين خاصة
واضبط --output-dir لمسار نتائج مستقل لكل تجربة.
"""

from __future__ import annotations

import argparse
import json
import logging
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "data" / "ppe-v1" / "data.yaml"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "training"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="تدريب نموذج كشف معدات الوقاية PPE.")
    parser.add_argument(
        "--data", type=Path, default=DEFAULT_DATASET, help="مسار ملف data.yaml"
    )
    parser.add_argument(
        "--model",
        default="yolo11n.pt",
        help="وزن مبدئي مسبق التدريب أو مسار وزن محلي معتمد.",
    )
    parser.add_argument("--epochs", type=int, default=100, help="عدد الحِقب التدريبية.")
    parser.add_argument("--imgsz", type=int, default=640, help="حجم الصورة للتدريب.")
    parser.add_argument(
        "--batch",
        default="-1",
        help="حجم الدفعة؛ -1 لاختيار تلقائي آمن من Ultralytics.",
    )
    parser.add_argument(
        "--device",
        default="0",
        help="0 لبطاقة CUDA الأولى، cpu للمعالج، أو mps لأجهزة Apple Silicon.",
    )
    parser.add_argument("--workers", type=int, default=4, help="عمّال تحميل البيانات.")
    parser.add_argument(
        "--patience", type=int, default=30, help="إيقاف مبكر عند توقف التحسن."
    )
    parser.add_argument("--seed", type=int, default=42, help="بذرة تكرار النتائج.")
    parser.add_argument(
        "--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="مجلد حفظ التجارب."
    )
    parser.add_argument(
        "--run-name", default=None, help="اسم التجربة؛ الافتراضي يتضمن الوقت."
    )
    parser.add_argument(
        "--resume", action="store_true", help="استئناف آخر نقطة حفظ داخل تجربة سابقة."
    )
    return parser.parse_args()


def parse_batch(value: str) -> int | float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(
            "--batch يجب أن يكون عدداً صحيحاً أو كسراً مثل 0.70 أو -1"
        ) from exc
    return int(parsed) if parsed.is_integer() else parsed


def ensure_dataset_layout(data_file: Path) -> None:
    if not data_file.is_file():
        raise FileNotFoundError(
            f"لم يُعثر على ملف البيانات: {data_file}. أضف الصور والوسوم ثم حدّث data.yaml."
        )

    required_paths = [
        data_file.parent / "images" / "train",
        data_file.parent / "images" / "val",
        data_file.parent / "labels" / "train",
        data_file.parent / "labels" / "val",
    ]
    missing = [str(path) for path in required_paths if not path.exists()]
    if missing:
        raise FileNotFoundError("بنية البيانات غير مكتملة: " + ", ".join(missing))


def write_run_metadata(
    output_dir: Path, run_name: str, args: argparse.Namespace
) -> None:
    metadata = {
        "run_name": run_name,
        "started_at": datetime.now(UTC).isoformat(),
        "platform": platform.platform(),
        "python": sys.version,
        "arguments": {
            key: str(value) if isinstance(value, Path) else value
            for key, value in vars(args).items()
        },
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    data_file = args.data.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    run_name = args.run_name or f"ppe-v1-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    ensure_dataset_layout(data_file)
    write_run_metadata(output_dir / run_name, run_name, args)

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError(
            "مكتبة ultralytics غير مثبّتة. نفّذ: pip install -r backend/requirements-dev.txt"
        ) from exc

    LOGGER.info(
        "بدء التدريب: model=%s data=%s device=%s", args.model, data_file, args.device
    )
    model = YOLO(args.model)
    results: Any = model.train(
        data=str(data_file),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=parse_batch(args.batch),
        device=args.device,
        workers=args.workers,
        patience=args.patience,
        seed=args.seed,
        pretrained=True,
        project=str(output_dir),
        name=run_name,
        exist_ok=False,
        save=True,
        save_period=10,
        plots=True,
        resume=args.resume,
    )

    LOGGER.info(
        "اكتمل التدريب. المخرجات: %s",
        getattr(results, "save_dir", output_dir / run_name),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
