#!/bin/bash
set -e

IMAGE_NAME="meowsic"
PORT="${PORT:-5000}"

docker build -t "$IMAGE_NAME" .
docker run --rm -p "0.0.0.0:$PORT:5000" "$IMAGE_NAME"
