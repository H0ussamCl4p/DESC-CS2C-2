FROM desc/features-rs AS features

FROM python:3.13-slim-bookworm
COPY --from=features /usr/local/bin/features /usr/local/bin/features
ENTRYPOINT ["python", "/repo/libs/features-rs/bench/benchmark.py"]
