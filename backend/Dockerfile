FROM python:3.12-slim

WORKDIR /app

# Install FFmpeg and system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY model_setup.py ./
COPY app ./app
COPY demo_fixtures ./demo_fixtures

RUN mkdir -p /app/storage /app/tmp

ENV PYTHONUNBUFFERED=1
ENV APP_MODE=demo
ENV PORT=8000

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
