# promptpack 看板镜像（零第三方依赖，纯 python:3.11-slim）
FROM python:3.11-slim

LABEL org.opencontainers.image.title="promptpack"
LABEL org.opencontainers.image.description="Versionable Prompt asset compiler (compile / render / guard / ledger / dashboard)"
LABEL org.opencontainers.image.licenses="MIT"

WORKDIR /opt/promptpack
COPY promptpack /opt/promptpack/promptpack
COPY configs /opt/promptpack/configs
COPY pack /opt/promptpack/pack
COPY pyproject.toml README.md LICENSE /opt/promptpack/

ENV PYTHONUNBUFFERED=1
ENV PROMPTPACK_PACK=/opt/promptpack/pack
ENV PROMPTPACK_PRESET=default

RUN useradd --create-home --shell /bin/bash promptpack && \
    chown -R promptpack:promptpack /opt/promptpack

USER promptpack
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/healthz',timeout=3).status==200 else 1)"

ENTRYPOINT ["python", "-m", "promptpack"]
CMD ["serve", "--pack", "/opt/promptpack/pack", "--host", "0.0.0.0", "--port", "8765"]
