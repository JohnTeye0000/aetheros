#!/bin/bash
# Build the kernel, run the end-to-end tests, then rerun the experiments.
#
#   ./reproduce.sh            tests only (a few minutes)
#   ./reproduce.sh full       tests, then every experiment plan (long)
#
# Needs: nightly Rust (pinned in rust-toolchain.toml), bootimage, QEMU, Python 3.
set -e
cd "$(dirname "$0")"
for tool in cargo qemu-system-x86_64 python3; do
  command -v "$tool" >/dev/null || { echo "missing: $tool"; exit 1; }
done
rustup component add rust-src llvm-tools-preview
command -v bootimage >/dev/null || cargo install bootimage
cargo bootimage --release
IMG=target/x86_64-unknown-none/release/bootimage-aetheros_kernel.bin
python3 tests/kernel_e2e.py
if [ "$1" = "full" ]; then
  experiments/run_all.sh "$IMG" experiments/results/rerun 6
  echo "Results are in experiments/results/rerun. See experiments/RESEARCH.md#how-to-reproduce for the analysis commands."
fi
