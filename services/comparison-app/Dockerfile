FROM python:3.13-slim-bookworm AS build
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore --prefix=/install -r requirements.txt \
 && cd /install/lib/python3.13/site-packages \
 && rm -rf pandas/tests pyarrow/tests pyarrow/include pyarrow/src \
 && find numpy -type d -name tests -prune -exec rm -rf {} +
COPY src /app/src
RUN python -m compileall -q /app/src

FROM python:3.13-slim-bookworm
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_BROWSER_SERVER_ADDRESS=localhost \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_FILE_WATCHER_TYPE=none \
    MALLOC_ARENA_MAX=2 \
    HOME=/tmp
COPY --from=build /install /usr/local
COPY --from=build /app/src /app/src
COPY demo /app/demo
WORKDIR /app/src
USER 10001
EXPOSE 8501
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --start-interval=2s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4)"]
CMD ["streamlit", "run", "app.py"]
