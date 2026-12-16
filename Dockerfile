FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY web ./web
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "if [ -n \"$ASTRA_BUNDLE_B64\" ]; then echo \"$ASTRA_BUNDLE_B64\" | base64 -d > /tmp/bundle.zip && export CASSANDRA_BUNDLE=/tmp/bundle.zip; fi; uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
