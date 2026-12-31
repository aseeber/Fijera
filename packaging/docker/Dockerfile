# Multi-stage container definitions for Fijera.
#   The headless target installs only the permissive [codecs,formats] extras.
#   It includes neither Qt nor GPLv3 readlif (available separately via [lif-gpl]).
#   The gui-offscreen target adds LGPLv3 PySide6-Essentials via [gui] and Qt runtime libs.
#
# Build examples (from repository root):
#   docker build -f packaging/docker/Dockerfile --target headless -t fijera:headless .
#   docker build -f packaging/docker/Dockerfile --target gui-offscreen -t fijera:gui-offscreen .

FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml LICENSE README.md CHANGELOG.md CITATION.cff ./
COPY licenses ./licenses
COPY src ./src

RUN python -m pip install --upgrade pip \
    && python -m pip install ".[codecs,formats]"


FROM python:3.12-slim AS headless

LABEL org.opencontainers.image.title="fijera" \
      org.opencontainers.image.description="Headless pure-Python ImageJ 1.x and cleanroom bioimaging engine (zero Qt)" \
      org.opencontainers.image.source="https://github.com/aseeber/Fijera" \
      org.opencontainers.image.licenses="LicenseRef-MITNC-1.0"

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

COPY --from=builder /opt/venv /opt/venv

# Build-time headless contract & smoke verification: zero Qt and working CLI.
RUN python -c "import importlib.util; assert importlib.util.find_spec('PySide6') is None, 'PySide6 leaked into headless image'" \
    && fijera --version \
    && fijera --no-prefs --info --json > /dev/null

RUN groupadd --gid 10001 fijera \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash fijera \
    && mkdir -p /data \
    && chown -R fijera:fijera /data

USER fijera
WORKDIR /data

ENTRYPOINT ["fijera"]
CMD ["--info"]


FROM headless AS gui-offscreen

LABEL org.opencontainers.image.description="Fijera with PySide6-Essentials configured for headless offscreen rendering"

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libegl1 \
        libxkbcommon0 \
        libdbus-1-3 \
        libfontconfig1 \
        libglib2.0-0 \
        fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml LICENSE README.md CHANGELOG.md CITATION.cff /tmp/fijera-src/
COPY licenses /tmp/fijera-src/licenses
COPY src /tmp/fijera-src/src

RUN python -m pip install --no-cache-dir "/tmp/fijera-src[gui]" \
    && rm -rf /tmp/fijera-src

ENV QT_QPA_PLATFORM=offscreen

RUN fijera --version \
    && fijera --no-prefs --info --json > /dev/null

USER fijera
WORKDIR /data

ENTRYPOINT ["fijera"]
CMD ["--info"]
