from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
import numpy as np
from PIL import Image, ImageDraw
import pytest
import tensorflow as tf

from app.main import create_app
from app.services.inference import (
    InferenceService,
    classify_cobb_severity,
    get_inference_service,
    preprocess_classifier,
    preprocess_cobb,
)


def _create_image_bytes(
    image_format: str = "PNG",
    size: tuple[int, int] = (240, 400),
    curved: bool = False,
) -> bytes:
    buffer = BytesIO()
    image = Image.new("RGB", size, color=(15, 15, 15))
    draw = ImageDraw.Draw(image)
    w, h = size
    cx = w // 2
    for idx, y in enumerate(range(30, h - 30, 18)):
        offset = int(28 * np.sin(idx * 0.45)) if curved else 0
        draw.rectangle([cx - 18 + offset, y, cx + 18 + offset, y + 12], fill=(215, 215, 215))
    image.save(buffer, format=image_format)
    return buffer.getvalue()


@pytest.fixture(scope="module")
def live_client():
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_health_endpoint_reports_loaded_models(live_client: TestClient) -> None:
    response = live_client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mock_mode"] is False
    assert payload["models_loaded"] is True
    assert payload["classifier_loaded"] is True
    assert payload["cobb_model_loaded"] is True
    assert payload["inference_available"] is True
    assert payload["detail"] is None
    assert payload["arduino_connected"] is False
    assert payload["arduino_port"] == "COM_UNAVAILABLE_TEST"
    assert isinstance(payload["arduino_detail"], str)
    assert payload["arduino_detail"]


def test_predict_valid_png_real_inference(live_client: TestClient) -> None:
    png_bytes = _create_image_bytes("PNG", curved=True)
    response = live_client.post(
        "/predict",
        files={"file": ("spine_xray.png", png_bytes, "image/png")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mock"] is False
    assert data["classification"] in {"Normal", "Scoliosis"}
    assert 0.0 <= data["confidence"] <= 1.0
    assert len(data["cobb_angles"]) == 3
    assert all(0.0 <= angle <= 180.0 for angle in data["cobb_angles"])
    assert data["max_cobb_angle"] == pytest.approx(max(data["cobb_angles"]))
    assert data["severity"] == classify_cobb_severity(data["max_cobb_angle"])
    assert data["gradcam_image"] is None


def test_predict_valid_jpeg_real_inference(live_client: TestClient) -> None:
    jpeg_bytes = _create_image_bytes("JPEG", curved=False)
    response = live_client.post(
        "/predict",
        files={"file": ("spine_xray.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mock"] is False
    assert data["classification"] in {"Normal", "Scoliosis"}
    assert len(data["cobb_angles"]) == 3


def test_predictions_are_computed_dynamically(live_client: TestClient) -> None:
    straight_bytes = _create_image_bytes("PNG", curved=False)
    curved_bytes = _create_image_bytes("PNG", curved=True)

    r1 = live_client.post("/predict", files={"file": ("straight.png", straight_bytes, "image/png")})
    r2 = live_client.post("/predict", files={"file": ("curved.png", curved_bytes, "image/png")})
    assert r1.status_code == 200
    assert r2.status_code == 200

    d1, d2 = r1.json(), r2.json()
    assert d1["cobb_angles"] != d2["cobb_angles"] or d1["confidence"] != d2["confidence"]


def test_preprocess_classifier_contract() -> None:
    img = Image.new("RGB", (200, 400), (128, 128, 128))
    buf = BytesIO()
    img.save(buf, format="PNG")

    tensor = preprocess_classifier(buf.getvalue())
    assert tuple(tensor.shape) == (1, 224, 224, 3)
    assert tensor.dtype == tf.float32
    assert float(tf.reduce_min(tensor)) == pytest.approx(128.0)
    assert float(tf.reduce_max(tensor)) == pytest.approx(128.0)


def test_preprocess_cobb_contract_preserves_aspect_and_pads_black() -> None:
    img = Image.new("RGB", (200, 400), (255, 255, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")

    tensor = preprocess_cobb(buf.getvalue())
    assert tuple(tensor.shape) == (1, 224, 224, 3)
    assert tensor.dtype == tf.float32
    assert float(tf.reduce_min(tensor)) == pytest.approx(0.0)
    assert float(tf.reduce_max(tensor)) == pytest.approx(1.0)
    # Left/right padded borders should be black (0.0), center should be white (1.0)
    assert float(tensor[0, 112, 0, 0]) == pytest.approx(0.0)
    assert float(tensor[0, 112, 112, 0]) == pytest.approx(1.0)


def test_severity_categorization_boundaries() -> None:
    assert classify_cobb_severity(0.0) == "Below scoliosis threshold"
    assert classify_cobb_severity(9.99) == "Below scoliosis threshold"
    assert classify_cobb_severity(10.0) == "Mild range"
    assert classify_cobb_severity(24.99) == "Mild range"
    assert classify_cobb_severity(25.0) == "Moderate range"
    assert classify_cobb_severity(39.99) == "Moderate range"
    assert classify_cobb_severity(40.0) == "Severe range"


def test_predict_rejects_invalid_extension(live_client: TestClient) -> None:
    png_bytes = _create_image_bytes("PNG")
    response = live_client.post(
        "/predict",
        files={"file": ("notes.txt", png_bytes, "text/plain")},
    )
    assert response.status_code == 400


def test_predict_rejects_corrupted_image_bytes(live_client: TestClient) -> None:
    response = live_client.post(
        "/predict",
        files={"file": ("corrupted.jpg", b"not-a-real-jpeg-file", "image/jpeg")},
    )
    assert response.status_code == 400


def test_predict_rejects_spoofed_format(live_client: TestClient) -> None:
    gif_buffer = BytesIO()
    Image.new("RGB", (16, 16)).save(gif_buffer, format="GIF")
    response = live_client.post(
        "/predict",
        files={"file": ("fake.png", gif_buffer.getvalue(), "image/png")},
    )
    assert response.status_code == 400


def test_predict_rejects_empty_file(live_client: TestClient) -> None:
    response = live_client.post(
        "/predict",
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert response.status_code == 400


def test_predict_rejects_oversized_file(live_client: TestClient, monkeypatch) -> None:
    from app.routes import predict as predict_module

    monkeypatch.setattr(predict_module, "MAX_FILE_SIZE_BYTES", 100)
    png_bytes = _create_image_bytes("PNG", size=(200, 200))
    assert len(png_bytes) > 100

    response = live_client.post(
        "/predict",
        files={"file": ("large.png", png_bytes, "image/png")},
    )
    assert response.status_code == 413


def test_missing_models_report_degraded_and_fail_explicitly(tmp_path: Path) -> None:
    broken_service = InferenceService(models_dir=tmp_path, mock_mode=False)
    broken_service.load_models()
    assert broken_service.models_loaded is False
    assert broken_service.inference_available is False
    assert broken_service.load_error is not None

    app = create_app()
    app.dependency_overrides[get_inference_service] = lambda: broken_service
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "degraded"
    assert health.json()["models_loaded"] is False
    assert health.json()["inference_available"] is False

    png_bytes = _create_image_bytes("PNG")
    pred = client.post("/predict", files={"file": ("xray.png", png_bytes, "image/png")})
    assert pred.status_code == 503


def test_invalid_model_outputs_are_rejected_without_clamping() -> None:
    class FakeTensor:
        def __init__(self, arr):
            self._arr = arr

        def numpy(self):
            return self._arr

    class FakeClassifier:
        def __call__(self, _x, training=False):
            return FakeTensor(np.array([[0.75]], dtype=np.float32))

    class FakeBadCobb:
        def __call__(self, _x, training=False):
            return FakeTensor(np.array([[-3.2, 18.0, 22.0]], dtype=np.float32))

    service = InferenceService(mock_mode=False)
    service.classifier_model = FakeClassifier()
    service.cobb_model = FakeBadCobb()

    app = create_app()
    app.dependency_overrides[get_inference_service] = lambda: service
    client = TestClient(app)

    png_bytes = _create_image_bytes("PNG")
    response = client.post("/predict", files={"file": ("xray.png", png_bytes, "image/png")})
    assert response.status_code == 500
    assert "invalid value" in response.json()["detail"].lower()
