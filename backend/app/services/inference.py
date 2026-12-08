import math
import os
from pathlib import Path
from typing import Any

import tensorflow as tf

from app.schemas.prediction import PredictionResponse, SeverityCategory

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
CLASSIFIER_MODEL_FILENAME = "scoliosis_classifier_retrained_v2.keras"
COBB_REGRESSOR_MODEL_FILENAME = "cobb_angle_baseline.keras"

EXPECTED_IMAGE_SIZE = (224, 224)
EXPECTED_INPUT_SHAPE = (None, 224, 224, 3)
EXPECTED_CLASSIFIER_OUTPUT_SHAPE = (None, 1)
EXPECTED_COBB_OUTPUT_SHAPE = (None, 3)

MIN_COBB_ANGLE = 0.0
MAX_COBB_ANGLE = 180.0

SEVERITY_THRESHOLDS: list[tuple[float, SeverityCategory]] = [
    (10.0, "Below scoliosis threshold"),
    (25.0, "Mild range"),
    (40.0, "Moderate range"),
]


class ModelNotReadyError(RuntimeError):
    """Raised when required ML models are not loaded or failed initialization."""


class InferenceOutputError(ValueError):
    """Raised when a model produces non-finite, malformed, or out-of-range outputs."""


def classify_cobb_severity(max_cobb_angle: float) -> SeverityCategory:
    """Map an estimated maximum Cobb angle to an illustrative project severity range."""
    for upper_bound, label in SEVERITY_THRESHOLDS:
        if max_cobb_angle < upper_bound:
            return label
    return "Severe range"


def preprocess_classifier(image_bytes: bytes) -> tf.Tensor:
    """Preprocess image bytes for the retrained scoliosis classifier (0-255, bilinear resize)."""
    image = tf.io.decode_image(
        image_bytes,
        channels=3,
        expand_animations=False,
    )
    image.set_shape([None, None, 3])
    image = tf.image.resize(
        image,
        EXPECTED_IMAGE_SIZE,
        method="bilinear",
    )
    image = tf.cast(image, tf.float32)
    return tf.expand_dims(image, axis=0)


def preprocess_cobb(image_bytes: bytes) -> tf.Tensor:
    """Preprocess image bytes for the Cobb-angle regressor (aspect-preserving black pad, 0-1)."""
    image = tf.io.decode_image(
        image_bytes,
        channels=3,
        expand_animations=False,
    )
    image.set_shape([None, None, 3])
    image = tf.image.resize_with_pad(
        image,
        EXPECTED_IMAGE_SIZE[0],
        EXPECTED_IMAGE_SIZE[1],
        method="bilinear",
    )
    image = tf.cast(image, tf.float32) / 255.0
    return tf.expand_dims(image, axis=0)


def _validate_model_io(
    model: Any,
    model_name: str,
    expected_output_shape: tuple[int | None, ...],
) -> None:
    input_shape = tuple(model.input_shape) if model.input_shape is not None else None
    output_shape = tuple(model.output_shape) if model.output_shape is not None else None

    if input_shape != EXPECTED_INPUT_SHAPE:
        raise ValueError(
            f"{model_name} has unexpected input shape {input_shape}; expected {EXPECTED_INPUT_SHAPE}."
        )
    if output_shape != expected_output_shape:
        raise ValueError(
            f"{model_name} has unexpected output shape {output_shape}; expected {expected_output_shape}."
        )


def _env_mock_mode() -> bool:
    return os.getenv("SCOLIOSIS_MOCK_MODE", "false").strip().lower() == "true"


class InferenceService:
    """Managed TensorFlow/Keras inference service decoupled from FastAPI route handlers."""

    def __init__(
        self,
        models_dir: Path | None = None,
        mock_mode: bool | None = None,
    ) -> None:
        self.models_dir = models_dir if models_dir is not None else MODELS_DIR
        self.mock_mode = _env_mock_mode() if mock_mode is None else mock_mode
        self.classifier_path = self.models_dir / CLASSIFIER_MODEL_FILENAME
        self.regressor_path = self.models_dir / COBB_REGRESSOR_MODEL_FILENAME

        self.classifier_model: Any = None
        self.cobb_model: Any = None
        self.load_error: str | None = None

    @property
    def classifier_loaded(self) -> bool:
        return self.classifier_model is not None

    @property
    def cobb_model_loaded(self) -> bool:
        return self.cobb_model is not None

    @property
    def models_loaded(self) -> bool:
        return self.classifier_loaded and self.cobb_model_loaded

    @property
    def inference_available(self) -> bool:
        return self.mock_mode or self.models_loaded

    def load_models(self) -> None:
        """Load both Keras models once on startup using safe deserialization defaults."""
        if self.mock_mode:
            self.load_error = None
            return

        self.classifier_model = None
        self.cobb_model = None
        self.load_error = None

        errors: list[str] = []

        if not self.classifier_path.is_file():
            errors.append(f"Missing classifier model file: {self.classifier_path.name}")
        else:
            try:
                classifier = tf.keras.models.load_model(
                    self.classifier_path,
                    compile=False,
                )
                _validate_model_io(
                    classifier,
                    CLASSIFIER_MODEL_FILENAME,
                    EXPECTED_CLASSIFIER_OUTPUT_SHAPE,
                )
                self.classifier_model = classifier
            except Exception as exc:
                errors.append(f"Failed to load {CLASSIFIER_MODEL_FILENAME}: {exc}")

        if not self.regressor_path.is_file():
            errors.append(f"Missing Cobb regressor model file: {self.regressor_path.name}")
        else:
            try:
                cobb_model = tf.keras.models.load_model(
                    self.regressor_path,
                    compile=False,
                )
                _validate_model_io(
                    cobb_model,
                    COBB_REGRESSOR_MODEL_FILENAME,
                    EXPECTED_COBB_OUTPUT_SHAPE,
                )
                self.cobb_model = cobb_model
            except Exception as exc:
                errors.append(f"Failed to load {COBB_REGRESSOR_MODEL_FILENAME}: {exc}")

        if errors:
            self.load_error = "; ".join(errors)

    def predict(self, image_bytes: bytes) -> PredictionResponse:
        if not image_bytes:
            raise ValueError("Image payload is empty.")

        if self.mock_mode:
            return self._mock_predict()

        if not self.models_loaded:
            reason = self.load_error or "Trained models are not loaded."
            raise ModelNotReadyError(f"Inference unavailable: {reason}")

        try:
            classifier_input = preprocess_classifier(image_bytes)
            cobb_input = preprocess_cobb(image_bytes)
        except tf.errors.InvalidArgumentError as exc:
            raise ValueError("Uploaded image could not be decoded for model preprocessing.") from exc

        raw_score_output = self.classifier_model(classifier_input, training=False).numpy()
        if raw_score_output.shape != (1, 1):
            raise InferenceOutputError(
                f"Classifier returned unexpected output shape {raw_score_output.shape}."
            )
        score = float(raw_score_output[0, 0])
        if not math.isfinite(score) or score < 0.0 or score > 1.0:
            raise InferenceOutputError(
                f"Classifier returned invalid probability score: {score}."
            )

        classification = "Scoliosis" if score >= 0.5 else "Normal"
        confidence = score if score >= 0.5 else 1.0 - score

        raw_angles_output = self.cobb_model(cobb_input, training=False).numpy()
        if raw_angles_output.shape != (1, 3):
            raise InferenceOutputError(
                f"Cobb-angle model returned unexpected output shape {raw_angles_output.shape}."
            )

        cobb_angles = [float(angle) for angle in raw_angles_output[0]]
        for idx, angle in enumerate(cobb_angles, start=1):
            if not math.isfinite(angle) or angle < MIN_COBB_ANGLE or angle > MAX_COBB_ANGLE:
                raise InferenceOutputError(
                    f"Cobb-angle model produced an invalid value for Angle {idx}: {angle:.3f}° "
                    f"(expected finite value within {MIN_COBB_ANGLE:.0f}°–{MAX_COBB_ANGLE:.0f}°)."
                )

        max_cobb_angle = max(cobb_angles)
        severity = classify_cobb_severity(max_cobb_angle)

        return PredictionResponse(
            mock=False,
            classification=classification,
            confidence=confidence,
            cobb_angles=cobb_angles,
            max_cobb_angle=max_cobb_angle,
            severity=severity,
            gradcam_image=None,
        )

    def _mock_predict(self) -> PredictionResponse:
        cobb_angles = [18.2, 28.4, 12.6]
        max_cobb_angle = max(cobb_angles)
        return PredictionResponse(
            mock=True,
            classification="Scoliosis",
            confidence=0.968,
            cobb_angles=cobb_angles,
            max_cobb_angle=max_cobb_angle,
            severity=classify_cobb_severity(max_cobb_angle),
            gradcam_image=None,
        )


_inference_service = InferenceService()


def get_inference_service() -> InferenceService:
    return _inference_service
