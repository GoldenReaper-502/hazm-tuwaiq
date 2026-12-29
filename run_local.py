"""تشغيل محلي للتجربة: يدرّب النموذج على بيانات عشوائية ثم يشغّل المنصة على جهازك فقط."""

import os
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.getenv("PORT", "8000"))

# قاعدة بيانات تجريبية مستقلة، وحسابات تجريبية، ولا اتصال من خارج الجهاز
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["APP_ENV"] = "development"
os.environ["DB_PATH"] = str(ROOT / "local_demo.db")


def main() -> None:
    import uvicorn

    from backend.platform.bootstrap import seed_demo_data
    from backend.smart_risk import model, risk, store, synth

    seed_demo_data()
    if store.readings().empty:
        store.add_readings(synth.generate())
    data = store.readings()
    bundle, info = model.train(data)
    risk.recommend(risk.assess(data, bundle))
    print(
        f"Model trained on {info['samples']} simulated samples, AUC={info['auc']:.2f}"
    )
    print(f"Open http://127.0.0.1:{PORT}  (user: admin  password: Admin@123)")
    if not os.getenv("NO_BROWSER"):
        threading.Timer(2, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=PORT)


if __name__ == "__main__":
    main()
