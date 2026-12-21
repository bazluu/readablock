FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .

RUN apt-get update \
  && apt-get install -y --no-install-recommends build-essential file \
    && pip install --no-cache-dir -r requirements.txt \
  && python -m nltk.downloader punkt punkt_tab \
  && apt-get purge -y --auto-remove build-essential \
  && rm -rf /var/lib/apt/lists/*

COPY . .

EXPOSE 8000

CMD ["python3", "manage.py", "runserver", "0.0.0.0:8000"]
