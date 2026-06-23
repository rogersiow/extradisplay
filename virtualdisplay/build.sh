#!/bin/bash
#
# Build the ExtraDisplay virtual-display helper (macOS only).
# Requires Xcode Command Line Tools:  xcode-select --install
#
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v swiftc >/dev/null 2>&1; then
  echo "error: swiftc not found. Install Xcode Command Line Tools:" >&2
  echo "       xcode-select --install" >&2
  exit 1
fi

echo "Compiling virtualdisplay …"
swiftc -O \
  -import-objc-header CGVirtualDisplay.h \
  main.swift \
  -framework CoreGraphics \
  -framework Foundation \
  -o virtualdisplay

echo "Built ./virtualdisplay"
echo "Run it with:  ./virtualdisplay --width 1920 --height 1200"
