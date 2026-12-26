#!/bin/sh
# Build & push multi-arch image. Usage: IMAGE=yourname/ordo:1.0.0 ./scripts/build-multiarch.sh
set -e
IMAGE="${IMAGE:-ordo:1.0.0}"
docker buildx create --use --name ordo-builder 2>/dev/null || docker buildx use ordo-builder
docker buildx build --platform linux/amd64,linux/arm64 -t "$IMAGE" --push .
