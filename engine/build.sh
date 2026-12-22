#!/bin/sh
set -eu
if [ -x .cache/cargo/bin/rustc ]; then
  export RUSTUP_HOME="$PWD/.cache/rustup" CARGO_HOME="$PWD/.cache/cargo"
  PATH="$CARGO_HOME/bin:$PATH"
fi
mkdir -p .cache
rustc --test engine/lib.rs -o .cache/engine-tests
.cache/engine-tests
rustc --target wasm32-unknown-unknown --crate-type=cdylib -C opt-level=z -C panic=abort -C strip=symbols engine/lib.rs -o src/metrics.wasm
chmod 644 src/metrics.wasm
