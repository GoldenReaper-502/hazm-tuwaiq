"""فحص جاهزية بيئة تدريب نموذج PPE.

التشغيل:
    python -m backend.ml.check_environment
"""

from __future__ import annotations

import platform
import sys


def main() -> int:
    print(f"Python: {sys.version.split()[0]}")
    print(f"System: {platform.platform()}")

    try:
        import torch
    except ImportError:
        print("PyTorch: غير مثبت")
        return 1

    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"CUDA runtime: {torch.version.cuda}")
        print(f"GPU: {torch.cuda.get_device_name(0)}")
        total_gib = torch.cuda.get_device_properties(0).total_memory / (1024**3)
        print(f"GPU memory: {total_gib:.1f} GiB")
    elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        print("MPS available: true")
    else:
        print("Accelerator: CPU only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
