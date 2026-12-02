
import json
import os
import tempfile
from pathlib import Path

# IMPORTANT: Set this BEFORE importing main,
# so tests never write into predictions.jsonl.

TEST_LOG = Path(tempfile.gettempdir()) / 'test_predictions.jsonl'

os.environ['PREDICTION_LOG'] = str(TEST_LOG)

import pytest

from fastapi.testclient import TestClient
from main import MODELS_DIR, app


# ---------- Test Data ----------

GOOD = {
    'cgpa': 8.2,
    'internships': 2,
    'projects': 4,
    'coding_score': 75
}

STRONG = {
    'cgpa': 9.5,
    'internships': 3,
    'projects': 6,
    'coding_score': 90
}

WEAK = {
    'cgpa': 5.0,
    'internships': 0,
    'projects': 0,
    'coding_score': 20
}


# ---------- Pytest Fixture ----------

@pytest.fixture(scope='module')
def client():

    # "with" runs the startup (lifespan),
    # so the model is loaded.

    with TestClient(app) as c:
        yield c


# ---------- API Contract ----------

def test_health(client):

    res = client.get('/health')

    assert res.status_code == 200

    assert res.json()['status'] == 'ok'


def test_model_info(client):

    body = client.get('/model-info').json()

    assert body['version'] in ('v1', 'v2')

    assert body['features'] == [
        'cgpa',
        'internships',
        'projects',
        'coding_score'
    ]


def test_predict_returns_valid_probability(client):

    res = client.post('/predict', json=GOOD)

    assert res.status_code == 200

    body = res.json()

    assert 0 <= body['placed_probability'] <= 1

    assert body['label'] in ('likely', 'unlikely')

    assert body['model_version']


# ---------- Validation ----------

def test_cgpa_above_10_is_rejected(client):

    assert client.post(
        '/predict',
        json={**GOOD, 'cgpa': 15}
    ).status_code == 422


def test_missing_field_is_rejected(client):

    bad = {
        k: v
        for k, v in GOOD.items()
        if k != 'projects'
    }

    assert client.post(
        '/predict',
        json=bad
    ).status_code == 422


def test_text_instead_of_number_is_rejected(client):

    assert client.post(
        '/predict',
        json={**GOOD, 'cgpa': 'high'}
    ).status_code == 422


# ---------- Behaviour (Sanity) Test ----------

def test_strong_student_beats_weak_student(client):

    strong = client.post(
        '/predict',
        json=STRONG
    ).json()

    weak = client.post(
        '/predict',
        json=WEAK
    ).json()

    assert (
        strong['placed_probability']
        > weak['placed_probability']
    )


# ---------- Batch ----------

def test_batch_matches_single_predictions(client):

    res = client.post(
        '/predict/batch',
        json={'students': [STRONG, WEAK]}
    )

    assert res.status_code == 200

    body = res.json()

    assert body['count'] == 2

    single = client.post(
        '/predict',
        json=STRONG
    ).json()

    assert (
        body['predictions'][0]['placed_probability']
        == single['placed_probability']
    )


def test_empty_batch_is_rejected(client):

    assert client.post(
        '/predict/batch',
        json={'students': []}
    ).status_code == 422


# ---------- Logging ----------

def test_prediction_is_logged(client):

    before = (
        len(TEST_LOG.read_text().splitlines())
        if TEST_LOG.exists()
        else 0
    )

    client.post('/predict', json=GOOD)

    lines = TEST_LOG.read_text().splitlines()

    assert len(lines) == before + 1

    record = json.loads(lines[-1])

    assert record['inputs']['cgpa'] == GOOD['cgpa']

    assert 'probability' in record


# ---------- Quality Gate ----------

@pytest.mark.parametrize('version', ['v1', 'v2'])
def test_saved_model_meets_quality_bar(version):

    meta = json.loads(
        (MODELS_DIR / version / 'meta.json').read_text()
    )

    assert meta['metrics']['roc_auc'] >= 0.7
