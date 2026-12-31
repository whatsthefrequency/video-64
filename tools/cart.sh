#!/bin/sh
# Assembles the player and puts an encoded film on a cartridge: cart.sh name     NTSC=1: for an NTSC machine, in build/ntsc
cd "$(dirname "$0")/.." || exit 1; b=build${NTSC:+/ntsc}; mkdir -p $b && python3 tools/layout.py > $b/layout.inc && python3 tools/words.py $b/words.bin || exit 1
sed "s:build/:$b/:g" src/main.cfg > $b/main.cfg
ca65 -I $b -o $b/boot.o src/boot.s && ld65 -C src/boot.cfg -o $b/boot.bin $b/boot.o &&
ca65 -I $b --bin-include-dir $b -g -o $b/main.o src/main.s && ld65 -C $b/main.cfg -Ln $b/main.lbl -m $b/main.map -o $b/main.bin $b/main.o && python3 tools/mkcrt.py "$1"
