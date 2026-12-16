FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# No serviceAccountKey.json is copied in - Cloud Run runs under a Google-
# managed service account, so the app uses Application Default Credentials
# instead (see app/firebase.py). This is the whole point of deploying here:
# no credential file ships anywhere, unlike the desktop app's bundled key.
ENV USE_APPLICATION_DEFAULT_CREDENTIALS=1
ENV PORT=8080

CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
