
"""CampusConnect Placement Predictor: a FastAPI service that serves a saved ML model."""

import json
import os
import threading
import time

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import joblib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from data import FEATURES


# ---------- Settings (all come from environment variables) ----------

MODELS_DIR = Path(__file__).parent / 'models'

ACTIVE_VERSION = os.getenv('MODEL_VERSION', 'v1')
SHADOW_VERSION = os.getenv('SHADOW_VERSION', '')

LOG_TARGET = os.getenv('PREDICTION_LOG', 'predictions.jsonl')  # A file name or the word 'stdout'
LOG_TO_STDOUT = LOG_TARGET.lower() == 'stdout'
LOG_FILE = Path(LOG_TARGET)

DEFAULT_ORIGINS = 'http://localhost:5173,http://localhost:8080'

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv('CORS_ORIGINS', DEFAULT_ORIGINS).split(',')
]

state = {}

log_lock = threading.Lock()


# ---------- Model Loading ----------

def load_model(version):

    folder = MODELS_DIR / version

    if not folder.exists():
        raise RuntimeError(
            f'Model folder not found: {folder}. Run python train.py first.'
        )

    model = joblib.load(folder / 'model.joblib')

    meta = json.loads(
        (folder / 'meta.json').read_text()
    )

    return model, meta


# ---------- Application Lifespan ----------

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Runs ONCE when the server starts, not on every request

    state['model'], state['meta'] = load_model(ACTIVE_VERSION)

    if SHADOW_VERSION and SHADOW_VERSION != ACTIVE_VERSION:

        state['shadow_model'], state['shadow_meta'] = load_model(
            SHADOW_VERSION
        )

    yield

    state.clear()


app = FastAPI(
    title='CampusConnect Placement Predictor',
    version='1.0',
    lifespan=lifespan
)


# ---------- CORS Configuration ----------

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=['GET', 'POST'],
    allow_headers=['*'],
)


# ---------- Request and Response Shapes ----------

class StudentFeatures(BaseModel):

    cgpa: float = Field(ge=0, le=10)

    internships: int = Field(ge=0, le=10)

    projects: int = Field(ge=0, le=20)

    coding_score: float = Field(ge=0, le=100)

    model_config = {
        'json_schema_extra': {
            'examples': [
                {
                    'cgpa': 8.2,
                    'internships': 2,
                    'projects': 4,
                    'coding_score': 75
                }
            ]
        }
    }


class Prediction(BaseModel):

    placed_probability: float

    label: str

    model_version: str


class BatchRequest(BaseModel):

    students: list[StudentFeatures] = Field(
        min_length=1,
        max_length=1000
    )


class BatchPrediction(BaseModel):

    model_version: str

    count: int

    predictions: list[Prediction]


# ---------- Helpers ----------

def to_row(student: StudentFeatures):

    return [
        getattr(student, name)
        for name in FEATURES
    ]


def label_for(prob: float) -> str:

    return 'likely' if prob >= 0.5 else 'unlikely'


# ---------- Model Scoring ----------

def score(rows):
    """Run the live model and the shadow model, if available."""

    started = time.perf_counter()

    probs = state['model'].predict_proba(rows)[:, 1]

    latency_ms = (time.perf_counter() - started) * 1000

    shadow_probs = None

    if 'shadow_model' in state:

        try:
            shadow_probs = state['shadow_model'].predict_proba(rows)[:, 1]

        except Exception:
            # A broken shadow model must NEVER affect real users.
            shadow_probs = None

    return probs, shadow_probs, latency_ms


# ---------- Prediction Logging ----------

def log_predictions(rows, probs, shadow_probs, latency_ms):
    """Write one JSON line per prediction. Log only inputs, never names or emails."""

    now = datetime.now(timezone.utc).isoformat(
        timespec='milliseconds'
    )

    lines = []

    for i, row in enumerate(rows):

        record = {
            'time': now,

            'model_version': state['meta']['version'],

            'inputs': dict(zip(FEATURES, row)),

            'probability': round(float(probs[i]), 4),

            'latency_ms': round(latency_ms, 2),
        }

        if shadow_probs is not None:

            record['shadow'] = {
                'version': state['shadow_meta']['version'],

                'probability': round(float(shadow_probs[i]), 4),
            }

        lines.append(json.dumps(record))

    with log_lock:
     if LOG_TO_STDOUT:
         print('\n'.join(lines), flush=True)  # The hosting platform collects stdout
     else:
        with LOG_FILE.open('a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')


# ---------- Endpoints ----------

@app.get('/health')
def health():

    return {
        'status': 'ok',
        'model_version': state['meta']['version']
    }


@app.get('/model-info')
def model_info():

    info = {
        k: v
        for k, v in state['meta'].items()
        if k != 'baseline'
    }

    shadow = state.get('shadow_meta')

    info['shadow_version'] = (
        shadow['version'] if shadow else None
    )

    return info


# Plain "def", not "async def":
# Model prediction is CPU-heavy, so FastAPI runs this in a worker thread.

@app.post('/predict', response_model=Prediction)
def predict(student: StudentFeatures):

    rows = [to_row(student)]

    probs, shadow_probs, latency_ms = score(rows)

    log_predictions(rows, probs, shadow_probs, latency_ms)

    prob = float(probs[0])

    return Prediction(
        placed_probability=round(prob, 4),
        label=label_for(prob),
        model_version=state['meta']['version'],
    )


@app.post('/predict/batch', response_model=BatchPrediction)
def predict_batch(request: BatchRequest):

    rows = [
        to_row(s)
        for s in request.students
    ]

    # ONE model call for all rows

    probs, shadow_probs, latency_ms = score(rows)

    log_predictions(rows, probs, shadow_probs, latency_ms)

    version = state['meta']['version']

    return BatchPrediction(
        model_version=version,

        count=len(rows),

        predictions=[
            Prediction(
                placed_probability=round(float(p), 4),
                label=label_for(float(p)),
                model_version=version,
            )
            for p in probs
        ],
    )
