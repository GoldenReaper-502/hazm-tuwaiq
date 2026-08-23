from __future__ import annotations

import pytest

from backend import ai_engine


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeBoxes:
    def __init__(self):
        self.xyxy = FakeTensor([[10.0, 20.0, 30.0, 40.0]])
        self.conf = FakeTensor([0.91])
        self.cls = FakeTensor([1])

    def __len__(self):
        return 1


class FakeResult:
    def __init__(self):
        self.boxes = FakeBoxes()
        self.names = {1: "helmet"}


def test_parse_boxes_returns_normalized_api_shape():
    objects = ai_engine._boxes_from_result(FakeResult())

    assert objects == [
        {
            "class": "helmet",
            "confidence": 0.91,
            "bbox": [10.0, 20.0, 30.0, 40.0],
            "box": [10.0, 20.0, 30.0, 40.0],
        }
    ]


def test_inference_fails_closed_when_no_model(monkeypatch):
    monkeypatch.setattr(ai_engine, "_decode_image", lambda _: object())
    monkeypatch.setattr(ai_engine, "_load_yolo", lambda: None)
    monkeypatch.setattr(ai_engine, "_MODEL_ERROR", "checkpoint missing")
    monkeypatch.setenv("ALLOW_MOCK_INFERENCE", "false")

    with pytest.raises(ai_engine.ModelUnavailableError, match="checkpoint missing"):
        ai_engine.detect_frame(b"image")


def test_mock_is_only_returned_when_explicitly_enabled(monkeypatch):
    monkeypatch.setattr(ai_engine, "_decode_image", lambda _: object())
    monkeypatch.setattr(ai_engine, "_load_yolo", lambda: None)
    monkeypatch.setenv("ALLOW_MOCK_INFERENCE", "true")

    response = ai_engine.detect_frame(b"image")

    assert response["is_mock"] is True
    assert response["available"] is False
    assert response["objects"] == []
