#!/bin/sh
# A film -> a cartridge: ./convert.sh film.mp4 [name] [start=SECOND] [seconds=LENGTH] [fit=1] [crop=w:h:x:y]   -> build/<name>.crt
# NTSC=1 ./convert.sh ...: for an NTSC machine, in build/ntsc
[ -f "$1" ] || { sed -n 2p "$0"; exit 1; }
film=$1; name=$(basename "$film" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9\n' '_'); shift
case "$1" in ''|*=*) ;; *) name=$1; shift ;; esac
here=$(cd "$(dirname "$0")" && pwd); python3 "$here/tools/film.py" "$film" "$name" "$@" && "$here/tools/cart.sh" "$name" && echo "Play it: ${NTSC:+NTSC=1 }./play.sh $here/build${NTSC:+/ntsc}/$name.crt"
