FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 CLEANFLOW_MODE=demo PORT=8000 \
    DEMO_DATABASE_PATH=/data/demo/cleanflow-demo.sqlite3 DATABASE_PATH=/data/local/cleanflow-local.sqlite3
WORKDIR /srv/cleanflow
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --system --uid 10001 --no-create-home cleanflow \
    && install -d -m 700 -o cleanflow /data
COPY app app
COPY static static
USER cleanflow
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --no-access-log --no-proxy-headers"]
