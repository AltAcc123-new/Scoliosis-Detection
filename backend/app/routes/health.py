from fastapi import APIRouter, Depends

from app.schemas.prediction import HealthResponse
from app.services.arduino import ArduinoService, get_arduino_service
from app.services.inference import InferenceService, get_inference_service

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    inference_service: InferenceService = Depends(get_inference_service),
    arduino_service: ArduinoService = Depends(get_arduino_service),
) -> HealthResponse:
    arduino = arduino_service.snapshot()
    return HealthResponse(
        status="ok" if inference_service.inference_available else "degraded",
        mock_mode=inference_service.mock_mode,
        models_loaded=inference_service.models_loaded,
        classifier_loaded=inference_service.classifier_loaded,
        cobb_model_loaded=inference_service.cobb_model_loaded,
        inference_available=inference_service.inference_available,
        detail=inference_service.load_error,
        arduino_connected=arduino["arduino_connected"],
        arduino_port=arduino["arduino_port"],
        arduino_detail=arduino["arduino_detail"],
    )
