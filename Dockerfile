FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu "torch==2.10.0+cpu" \
    && pip install -r requirements.txt

COPY api ./api
COPY analytics ./analytics
COPY data/ai ./data/ai
COPY docs ./docs
COPY ml ./ml
COPY rag ./rag
COPY scripts ./scripts
COPY dashboard/web ./dashboard/web

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]