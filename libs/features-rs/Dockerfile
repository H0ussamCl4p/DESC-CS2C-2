FROM rust:1.100.1-slim-bookworm AS build
WORKDIR /app
COPY . .
RUN cargo test --locked && cargo build --release --locked

FROM debian:bookworm-slim
COPY --from=build /app/target/release/features /usr/local/bin/features
ENTRYPOINT ["features"]
