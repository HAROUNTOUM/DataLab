FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini start.sh ./
COPY app ./app
COPY migrations ./migrations
COPY scripts ./scripts
EXPOSE 8000
# start.sh migrates, seeds the flags from PROTEUS_FLAGS_JSON, creates the organizer from ADMIN_EMAIL/ADMIN_PASSWORD,
# then serves ONE worker (the in-memory limits and locks assume a single process).
CMD ["sh", "start.sh"]
