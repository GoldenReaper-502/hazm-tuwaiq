from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
INDICATORS = list(CFG["indicators"])
FIELDS = INDICATORS + ["incidents"]

