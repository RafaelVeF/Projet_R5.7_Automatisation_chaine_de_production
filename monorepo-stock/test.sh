#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker build --progress=plain --no-cache -f tests/Dockerfile .
