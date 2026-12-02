
FROM python:3.12-slim

WORKDIR /app

# Dependencies first (cached layer), code second
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Train INSIDE the image
# The model is saved with the SAME library versions that load it
RUN python train.py

ENV PYTHONUNBUFFERED=1
ENV MODEL_VERSION=v1
ENV PREDICTION_LOG=/tmp/predictions.jsonl

EXPOSE 8000

USER nobody

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
