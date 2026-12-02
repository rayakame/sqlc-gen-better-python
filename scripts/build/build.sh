#!/bin/bash
set -euo pipefail

echo "=== Building the Go WASM plugin ================================="
export GOOS=wasip1
export GOARCH=wasm
go build -o sqlc-gen-better-python.wasm plugin/main.go

SHA256_HASH=$(sha256sum sqlc-gen-better-python.wasm | awk '{print $1}')
echo "SHA-256: $SHA256_HASH"

echo "Patching root sqlc.yaml..."
sed -i.bak -E "s/(sha256: )[^[:space:]]+/\\1$SHA256_HASH/" sqlc.yaml
rm -f sqlc.yaml.bak

echo "=== Done - sqlc.yaml updated with SHA-256 $SHA256_HASH ==========="
