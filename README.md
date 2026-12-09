# Scoliosis Detect

Deep learning web application for frontal spinal radiograph scoliosis classification and Cobb-angle estimation.

> **Disclaimer:** AI-generated estimates are intended for research and educational use and must not replace professional medical assessment. Uploaded radiographs are processed in memory and are not stored permanently or transmitted to external services.

## Architecture

- **Frontend**: React, Vite, Tailwind CSS, Lucide React
- **Backend**: Python, FastAPI, Uvicorn, Pillow, TensorFlow (`2.22.0`), Keras (`3.13.2`) — CPU inference

```text
Scoliosis-Detection/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Footer.jsx
│   │   │   ├── Header.jsx
│   │   │   ├── ResultsDashboard.jsx
│   │   │   └── UploadPanel.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   │   ├── health.py
│   │   │   └── predict.py
│   │   ├── schemas/
│   │   │   └── prediction.py
│   │   └── services/
│   │       ├── arduino.py
│   │       └── inference.py
│   ├── models/
│   │   ├── scoliosis_classifier_retrained_v2.keras
│   │   ├── cobb_angle_baseline.keras
│   │   └── cobb_angle_results.json
│   ├── tests/
│   │   └── test_api.py
│   ├── pyproject.toml
│   └── requirements.txt
├── hardware/
│   └── scoliosis_indicator.ino
├── .gitignore
└── README.md
```

## Model Integration & Limitations

Two MobileNetV2 models saved with Keras `3.13.2` are loaded once during FastAPI lifespan startup via `tf.keras.models.load_model(..., compile=False)`:

1. **`scoliosis_classifier_retrained_v2.keras`**
   - Input `(None, 224, 224, 3)`, `float32`, bilinear resize directly to `224 × 224` in `0–255` pixel range (internal `Rescaling(1/127.5, offset=-1)`).
   - Output `(None, 1)` sigmoid score (`>= 0.5` → `Scoliosis`, `< 0.5` → `Normal`).
   - Reported classifier accuracy has potential evaluation leakage concerns and is not presented as independently verified.
2. **`cobb_angle_baseline.keras`**
   - Input `(None, 224, 224, 3)`, `float32`, aspect-preserving resize with centered black padding normalized to `0–1` (internal `Rescaling(2.0, offset=-1.0)`).
   - Output `(None, 3)` linear regression angles (`Angle 1`, `Angle 2`, `Angle 3`).
   - Trained on the Spinal-AI2024 synthetic dataset (`4,000` synthetic test X-rays: `4.93°` MAE, `6.78°` RMSE in `backend/models/cobb_angle_results.json`); real-world clinical accuracy has not been established.

## Prerequisites

- **Python** `3.11+` (verified on Python `3.14.0` with TensorFlow `2.22.0` and Keras `3.13.2`)
- **Node.js** `18+` and **npm**
- **Optional:** Arduino Uno on `COM3` at `9600` baud, with `hardware/scoliosis_indicator.ino` already uploaded. The built-in LED is pin 13. The app starts and analyzes radiographs normally when the board is absent.

## Windows Startup Instructions

Open two PowerShell terminals from the repository root (`Scoliosis-Detection`).

### 1. Start the Backend (FastAPI + Uvicorn)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Verify model and Arduino status at `http://127.0.0.1:8000/health`.

The header shows **Arduino connected** or **Arduino offline**. Offline is expected when nothing is plugged in; analysis does not depend on the board.

Optional environment variables (defaults shown):

```powershell
$env:ARDUINO_PORT = "COM3"
$env:ARDUINO_BAUDRATE = "9600"
$env:ARDUINO_BOOT_DELAY = "2.0"   # seconds to wait after the Uno resets on serial open
```

### 2. Start the Frontend (React + Vite)

In a second PowerShell terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(Use `npm.cmd` if PowerShell execution policy blocks `npm.ps1`.)*

Open the application at `http://127.0.0.1:5173`.

## API Endpoints

- `GET /health` — Reports `status` (`ok` or `degraded`), `mock_mode`, `classifier_loaded`, `cobb_model_loaded`, `models_loaded`, `inference_available`, `detail`, `arduino_connected`, `arduino_port`, and `arduino_detail`. A missing Arduino does not change `status`; model readiness does.
- `POST /predict` — Accepts a frontal spinal X-ray via `multipart/form-data` (`file`), validates image extension/MIME/size/content, runs both models independently, and returns:

```json
{
  "mock": false,
  "classification": "Scoliosis",
  "confidence": 0.822,
  "cobb_angles": [12.54, 27.26, 21.79],
  "max_cobb_angle": 27.26,
  "severity": "Moderate range",
  "gradcam_image": null
}
```

*(Optional testing flag: set `SCOLIOSIS_MOCK_MODE=true` to run deterministic mock responses; default is `false`. Mock predictions never send the LED-on byte.)*

## Arduino Indicator

`backend/app/services/arduino.py` owns the serial connection. FastAPI's lifespan opens it on startup, sends `0` when the port is available, and sends `0` again before closing on shutdown. After a real (non-mock) prediction, the API sends `1` when the classifier label is `Scoliosis` and `0` when it is `Normal`. Failed analysis also sends `0` when the port is open.

The service uses a lock around open, probe, write, and close. If a write fails, it closes the port and tries once to reconnect. The next health check also attempts to reconnect, so unplugging and plugging the board back in does not require a server restart. Serial errors are logged and do not fail the HTTP request.

Firmware matching that protocol is in `hardware/scoliosis_indicator.ino`.

```text
'1' -> built-in LED ON
'0' -> built-in LED OFF
```

## Running Tests & Production Build

Backend tests (from `backend/`):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Tests set `ARDUINO_PORT` to an unavailable name, so they do not open a connected board.

Frontend production build (from `frontend/`):

```powershell
npm.cmd run build
```
