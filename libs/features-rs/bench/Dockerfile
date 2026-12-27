FROM desc/features-rs AS rust

FROM python:3.13-slim-bookworm AS cpp
RUN apt-get update && apt-get install -y --no-install-recommends g++
WORKDIR /app
ADD --checksum=sha256:d5f2b07bfa87cebb2a9a23950a9b6fb5887cd06effe5a4b7b7b1ae994c72c314 https://github.com/simdjson/simdjson/releases/download/v5.6.0/simdjson.h .
ADD --checksum=sha256:8eb30c3e5c3b0c752ce5e379970e9a3ee7f678e595e6cbab2b6c98576ae557a2 https://github.com/simdjson/simdjson/releases/download/v5.6.0/simdjson.cpp .
COPY features.cpp .
RUN g++ -std=c++20 -O3 -DNDEBUG -static-libstdc++ -static-libgcc -Wall features.cpp simdjson.cpp -o features-cpp

FROM python:3.13-slim-bookworm
COPY --from=rust /usr/local/bin/features /usr/local/bin/features-rs
COPY --from=cpp /app/features-cpp /usr/local/bin/features-cpp
ENTRYPOINT ["python", "/repo/libs/features-rs/bench/benchmark.py"]
