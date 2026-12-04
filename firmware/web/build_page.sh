#!/bin/sh
# Builds the visual breadboard: compiles the bench to WebAssembly and embeds it into one HTML file that opens
# straight from disk (file://), with no server and no network. Output: firmware/web/dist/breadboard.html
set -e
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
docker run --rm -u "$(id -u):$(id -g)" -v "$repo:/r" -w /r/firmware -e CARGO_HOME=/r/firmware/.cargo-cache agrale-rust \
    cargo build --quiet --release -p web --target wasm32-unknown-unknown
mkdir -p "$here/dist"
python3 - "$repo/firmware/target/wasm32-unknown-unknown/release/web.wasm" "$here/page/breadboard.html" "$here/dist/breadboard.html" <<'PY'
import base64, sys
wasm, template, out = sys.argv[1:]
page = open(template, encoding="utf-8").read().replace("__WASM_BASE64__", base64.b64encode(open(wasm, "rb").read()).decode())
open(out, "w", encoding="utf-8").write(page)
print(out)
PY
