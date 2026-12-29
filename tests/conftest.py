"""إعدادات مشتركة للاختبارات تمنع تسرب متغيرات بيئة الإنتاج إليها."""

from __future__ import annotations

import os

os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-only-secret-key-with-at-least-thirty-two-characters"
os.environ["ALLOW_MOCK_INFERENCE"] = "false"
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
