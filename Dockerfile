# python:3.12-slim as of 2026-12-03. Refresh by running:
#   docker pull python:3.12-slim && docker inspect --format '{{index .RepoDigests 0}}' python:3.12-slim
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

# Run as a dedicated non-root user rather than the image default (root).
# The host-mounted ./data volume (docker-compose.yml) must be writable
# by this UID/GID for the audit database to be created.
#
# UPGRADING AN EXISTING DEPLOYMENT: if ./data (and audit.db within it)
# was created by an earlier image version that ran as root, it will be
# owned by root and unwritable by this non-root user -- the service
# will fail to start (sqlite3.OperationalError: attempt to write a
# readonly database) when it tries to apply a schema migration. Before
# deploying this version, run on the host:
#   sudo chown -R 1000:1000 /path/to/trustbot/data
# (confirmed in production at /root/docker/trustbot/data).
RUN groupadd --gid 1000 trustbot && \
    useradd --uid 1000 --gid trustbot --no-create-home trustbot && \
    chown -R trustbot:trustbot /app
USER trustbot

EXPOSE 8080

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
