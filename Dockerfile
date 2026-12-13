# forest-i gateway: FastAPI server + dashboard on port 8000
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# opencv-python-headless is only for the webcam card; the server runs without it
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt opencv-python-headless

COPY backend/ backend/
COPY frontend/ frontend/

# readings, alerts and the hotspot cache live here, mount it to keep them
VOLUME /app/data
EXPOSE 8000
CMD ["uvicorn", "main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
