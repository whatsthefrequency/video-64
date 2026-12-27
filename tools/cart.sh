#!/bin/sh
# Assembles the player and puts an encoded film on a cartridge: cart.sh name
cd "$(dirname "$0")/.." && mkdir -p build && python3 tools/layout.py > build/layout.inc || exit 1
ca65 -I build -o build/boot.o src/boot.s && ld65 -C src/boot.cfg -o build/boot.bin build/boot.o &&
ca65 -I build -g -o build/main.o src/main.s && ld65 -C src/main.cfg -Ln build/main.lbl -m build/main.map -o build/main.bin build/main.o && python3 tools/mkcrt.py "$1"
