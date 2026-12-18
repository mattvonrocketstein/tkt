# The slim tkt as a container image: the script over the distro's fossil, jq and bash; built with src/libtkt as its context.
ARG BASE=debian:trixie-slim

FROM ${BASE} AS tkt-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends bash fossil jq git curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY tkt /usr/local/bin/tkt
RUN git config --system --add safe.directory '*'
WORKDIR /work
ENTRYPOINT ["tkt"]
