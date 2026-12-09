import threading
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from serial import SerialException

from app.main import create_app, get_arduino_service, get_inference_service
from app.schemas.prediction import PredictionResponse
from app.services.arduino import ArduinoService
from app.services.inference import InferenceOutputError


class FakePort:
    def __init__(self, port, baudrate, timeout, write_timeout):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.write_timeout = write_timeout
        self.is_open = True
        self.writes: list[bytes] = []
        self.fail_writes = 0
        self.raise_on_probe = False
        self._in_waiting = 0

    @property
    def in_waiting(self):
        if self.raise_on_probe:
            raise SerialException("device unplugged")
        return self._in_waiting

    def write(self, data):
        if self.fail_writes:
            self.fail_writes -= 1
            raise SerialException("device disconnected")
        payload = bytes(data)
        self.writes.append(payload)
        return len(payload)

    def flush(self):
        return None

    def reset_input_buffer(self):
        return None

    def close(self):
        self.is_open = False


class FakeFactory:
    def __init__(self):
        self.ports: list[FakePort] = []

    def __call__(self, **kwargs):
        port = FakePort(**kwargs)
        self.ports.append(port)
        return port


def _service(factory: FakeFactory | None = None) -> tuple[ArduinoService, FakeFactory]:
    factory = factory or FakeFactory()
    service = ArduinoService(
        port="COM3",
        baudrate=9600,
        boot_delay_seconds=0,
        serial_factory=factory,
    )
    return service, factory


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (32, 32), (20, 20, 20)).save(buffer, format="PNG")
    return buffer.getvalue()


def _prediction(classification: str, mock: bool) -> PredictionResponse:
    return PredictionResponse(
        mock=mock,
        classification=classification,
        confidence=0.91,
        cobb_angles=[12.0, 18.0, 9.0],
        max_cobb_angle=18.0,
        severity="Mild range",
        gradcam_image=None,
    )


class ScriptedInference:
    def __init__(self, response: PredictionResponse | None = None, error: Exception | None = None):
        self._response = response
        self._error = error

    def predict(self, image_bytes: bytes) -> PredictionResponse:
        if self._error is not None:
            raise self._error
        assert self._response is not None
        return self._response


class RecordingArduino:
    def __init__(self):
        self.calls: list[tuple] = []

    def signal_classification(self, classification: str, *, mock: bool) -> bool:
        self.calls.append(("classification", classification, mock))
        return True

    def signal_analysis_failed(self) -> bool:
        self.calls.append(("failed",))
        return True

    def snapshot(self) -> dict:
        return {
            "arduino_connected": True,
            "arduino_port": "COM3",
            "arduino_detail": None,
        }


def test_connect_turns_led_off_and_missing_board_is_nonfatal() -> None:
    service, factory = _service()
    assert service.connect() is True
    assert factory.ports[0].writes == [b"0"]
    assert service.connected is True

    def missing(**kwargs):
        raise SerialException("could not open port")

    offline = ArduinoService(port="COM9", baudrate=9600, boot_delay_seconds=0, serial_factory=missing)
    assert offline.connect() is False
    assert offline.connected is False
    assert offline.set_led(True) is False
    offline.shutdown()
    snapshot = offline.snapshot()
    assert snapshot["arduino_connected"] is False
    assert snapshot["arduino_port"] == "COM9"
    assert snapshot["arduino_detail"]


def test_real_results_send_classifier_bytes_and_mock_never_sends_on() -> None:
    service, factory = _service()
    assert service.connect() is True
    port = factory.ports[0]
    port.writes.clear()

    assert service.signal_classification("Scoliosis", mock=True) is True
    assert service.signal_classification("Normal", mock=False) is True
    assert service.signal_classification("Scoliosis", mock=False) is True
    assert service.signal_analysis_failed() is True
    assert port.writes == [b"0", b"0", b"1", b"0"]

    service.shutdown()
    assert port.writes[-1] == b"0"
    assert port.is_open is False
    assert service.connected is False


def test_disconnect_and_reconnect_before_retrying_the_write() -> None:
    service, factory = _service()
    assert service.connect() is True
    factory.ports[0].fail_writes = 1

    assert service.set_led(True) is True
    assert len(factory.ports) == 2
    assert factory.ports[0].is_open is False
    assert factory.ports[1].writes == [b"1"]
    assert service.connected is True

    factory.ports[1].raise_on_probe = True
    snapshot = service.snapshot()
    assert snapshot["arduino_connected"] is True
    assert factory.ports[-1].writes == [b"0"]
    assert service.port == "COM3"


def test_serial_access_is_serialized_across_threads() -> None:
    service, factory = _service()
    assert service.connect() is True
    errors: list[BaseException] = []

    def worker(index: int) -> None:
        try:
            if not service.set_led(index % 2 == 0):
                errors.append(RuntimeError("write failed"))
        except BaseException as exc:  # noqa: BLE001 - the test records unexpected thread failures
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert len(factory.ports) == 1
    payloads = factory.ports[0].writes
    assert payloads[0] == b"0"
    assert len(payloads) == 21
    assert all(payload in {b"0", b"1"} for payload in payloads)


def test_lifespan_turns_led_off_on_startup_and_shutdown(monkeypatch) -> None:
    service, factory = _service()
    monkeypatch.setattr("app.main.get_arduino_service", lambda: service)
    monkeypatch.setattr(get_inference_service(), "load_models", lambda: None)

    with TestClient(create_app()):
        assert factory.ports[0].writes[0] == b"0"
        assert service.connected is True

    assert factory.ports[0].writes[-1] == b"0"
    assert service.connected is False


def test_health_reports_connected_arduino_without_changing_model_status() -> None:
    service, _factory = _service()
    app = create_app()
    app.dependency_overrides[get_arduino_service] = lambda: service
    client = TestClient(app)

    payload = client.get("/health").json()
    assert payload["arduino_connected"] is True
    assert payload["arduino_port"] == "COM3"
    assert payload["arduino_detail"] is None
    assert "status" in payload
    assert "models_loaded" in payload


def _client_with(inference: ScriptedInference, arduino: RecordingArduino) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_inference_service] = lambda: inference
    app.dependency_overrides[get_arduino_service] = lambda: arduino
    return TestClient(app)


def test_predict_routes_real_and_mock_results_to_hardware() -> None:
    png = _png_bytes()

    scoliosis = RecordingArduino()
    client = _client_with(ScriptedInference(_prediction("Scoliosis", mock=False)), scoliosis)
    response = client.post("/predict", files={"file": ("xray.png", png, "image/png")})
    assert response.status_code == 200
    assert scoliosis.calls == [("classification", "Scoliosis", False)]

    normal = RecordingArduino()
    client = _client_with(ScriptedInference(_prediction("Normal", mock=False)), normal)
    response = client.post("/predict", files={"file": ("xray.png", png, "image/png")})
    assert response.status_code == 200
    assert normal.calls == [("classification", "Normal", False)]

    mocked = RecordingArduino()
    client = _client_with(ScriptedInference(_prediction("Scoliosis", mock=True)), mocked)
    response = client.post("/predict", files={"file": ("xray.png", png, "image/png")})
    assert response.status_code == 200
    assert response.json()["mock"] is True
    assert mocked.calls == [("classification", "Scoliosis", True)]


def test_failed_analysis_requests_led_off() -> None:
    arduino = RecordingArduino()
    client = _client_with(
        ScriptedInference(error=InferenceOutputError("invalid value for Angle 1")),
        arduino,
    )
    response = client.post(
        "/predict",
        files={"file": ("xray.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 500
    assert arduino.calls == [("failed",)]
