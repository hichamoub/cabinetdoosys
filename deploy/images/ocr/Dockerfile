# Image doo6/ocr : Tesseract (fra, ara, eng) + OpenCV + pdf2image + FastAPI + couche multi-LLM (litellm).
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara tesseract-ocr-eng poppler-utils libgl1 libglib2.0-0 curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY ai/cab_ocr/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY ai/cab_ocr/ /app/cab_ocr/
RUN useradd -r -u 1001 ocr && chown -R ocr /app
USER ocr
EXPOSE 8020
HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD curl -fs http://127.0.0.1:8020/health || exit 1
CMD ["uvicorn", "cab_ocr.app:app", "--host", "0.0.0.0", "--port", "8020"]
