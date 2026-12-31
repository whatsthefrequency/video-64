#!/bin/sh
# Every picture, every sample, and freeze, back and forward of build/<name>.crt in VICE against the encoder: ./test.sh name     NTSC=1 ./test.sh name: the one in build/ntsc
[ -n "$1" ] || { sed -n 2p "$0"; exit 1; }
cd "$(dirname "$0")" && python3 tools/live.py "$1" shots=60 && python3 tools/hear.py "$1" && python3 tools/tape.py "$1"
