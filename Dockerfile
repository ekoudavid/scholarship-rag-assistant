FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY widget/ widget/
WORKDIR /app/backend
ENV PORT=8000
CMD uvicorn app:app --host 0.0.0.0 --port ${PORT}
