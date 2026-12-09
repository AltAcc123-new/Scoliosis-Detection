from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.schemas.prediction import PredictionResponse
from app.services.arduino import ArduinoService, get_arduino_service
from app.services.inference import (
    InferenceOutputError,
    InferenceService,
    ModelNotReadyError,
    get_inference_service,
)

router = APIRouter(tags=["prediction"])

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG"}


def _validate_file_metadata(file: UploadFile) -> None:
    filename = (file.filename or "").strip()
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension. Only JPG, JPEG, and PNG files are allowed.",
        )

    content_type = (file.content_type or "").lower().strip()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported media type. Only JPEG and PNG images are allowed.",
        )


def _validate_image_bytes(contents: bytes) -> None:
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    try:
        with Image.open(BytesIO(contents)) as img:
            if img.format not in ALLOWED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid image format. File content must be a valid JPEG or PNG image.",
                )
            img.verify()

        with Image.open(BytesIO(contents)) as img:
            img.load()
            width, height = img.size
            if width < 1 or height < 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Image has invalid dimensions.",
                )
    except HTTPException:
        raise
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image dimensions exceed safe processing limits.",
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file. Please upload a valid JPG, JPEG, or PNG image.",
        ) from exc


@router.post("/predict", response_model=PredictionResponse)
async def predict_scoliosis(
    file: UploadFile = File(...),
    inference_service: InferenceService = Depends(get_inference_service),
    arduino_service: ArduinoService = Depends(get_arduino_service),
) -> PredictionResponse:
    try:
        _validate_file_metadata(file)

        contents = await file.read(MAX_FILE_SIZE_BYTES + 1)
        if len(contents) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="File exceeds the 15 MB maximum upload size.",
            )

        _validate_image_bytes(contents)

        try:
            result = inference_service.predict(contents)
        except ModelNotReadyError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except InferenceOutputError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
    except HTTPException:
        arduino_service.signal_analysis_failed()
        raise

    arduino_service.signal_classification(result.classification, mock=result.mock)
    return result
