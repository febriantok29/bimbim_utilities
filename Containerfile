# bimbim utilities: web + Python + the system tools the converters need (no installs on the Mac).

# Stage 1: build the Vue UI (served by Flask at /next/). Type-check and unit tests gate the build.
FROM docker.io/library/node:22-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm test && npm run build

# Stage 2: the app
FROM docker.io/library/python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 BIMBIM_CONTAINER=1

# ffmpeg: video | tesseract + ghostscript + qpdf + unpaper: OCR | poppler: PDF thumbnails | libgl1, libglib2.0-0: pdf2docx (OpenCV) | DejaVu: label/watermark font
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg tesseract-ocr tesseract-ocr-eng tesseract-ocr-ind ghostscript qpdf unpaper poppler-utils \
        libgl1 libglib2.0-0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
COPY --from=ui /ui/dist frontend/dist
EXPOSE 5050
# One worker: build/brew job state lives in memory. Threads keep other pages usable while a video converts; the long timeout is for that conversion.
CMD ["gunicorn", "--bind", "0.0.0.0:5050", "--workers", "1", "--threads", "8", "--timeout", "900", "app:app"]
