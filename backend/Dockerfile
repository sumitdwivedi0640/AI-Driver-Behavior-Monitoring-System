FROM python:3.11-slim

WORKDIR /app

# System deps (OpenCV often needs these)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Optional: install LSTM scorer deps (TensorFlow)
# To enable, uncomment the next two lines and rebuild:
# COPY requirements-lstm.txt .
# RUN pip install --no-cache-dir -r requirements-lstm.txt

COPY app ./app

EXPOSE 8000

ENV PYTHONUNBUFFERED=1

# For production you can use:
# gunicorn -k uvicorn.workers.UvicornWorker -w 2 -b 0.0.0.0:8000 app.main:app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

