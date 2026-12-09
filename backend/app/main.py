from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import health_router, predict_router
from app.services.arduino import get_arduino_service
from app.services.inference import get_inference_service


def _get_cors_origins() -> list[str]:
    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    )
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    arduino_service = get_arduino_service()
    inference_service = get_inference_service()
    try:
        arduino_service.connect()
        inference_service.load_models()
        yield
    finally:
        arduino_service.shutdown()


def create_app() -> FastAPI:
    application = FastAPI(
        title="Scoliosis Detect API",
        description="Deep learning API for frontal spinal radiograph scoliosis classification and Cobb-angle estimation.",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_get_cors_origins(),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(predict_router)

    return application


app = create_app()
