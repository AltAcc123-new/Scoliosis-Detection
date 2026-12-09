from typing import Literal
from pydantic import BaseModel, Field

SeverityCategory = Literal[
    "Below scoliosis threshold",
    "Mild range",
    "Moderate range",
    "Severe range",
]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    mock_mode: bool
    models_loaded: bool
    classifier_loaded: bool
    cobb_model_loaded: bool
    inference_available: bool
    detail: str | None = None
    arduino_connected: bool = False
    arduino_port: str = "COM3"
    arduino_detail: str | None = None


class PredictionResponse(BaseModel):
    mock: bool
    classification: Literal["Normal", "Scoliosis"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    cobb_angles: list[float] = Field(..., min_length=3, max_length=3)
    max_cobb_angle: float = Field(..., ge=0.0, le=180.0)
    severity: SeverityCategory
    gradcam_image: str | None = None
