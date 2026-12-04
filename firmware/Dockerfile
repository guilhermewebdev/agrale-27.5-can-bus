# Ferramentas do firmware: Rust estável + alvo WebAssembly (protoboard visual) + Python (a bancada exporta a rede
# elétrica das tabelas do KiCad em Python na compilação).
# docker build -t agrale-rust firmware/
FROM rust:1-slim
RUN rustup target add wasm32-unknown-unknown && apt-get update && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
