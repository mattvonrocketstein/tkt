FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends universal-ctags && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir ast-grep-cli
WORKDIR /src
