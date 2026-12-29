#!/bin/sh
# The cartridge $CRT without a window's speed limit; a screenshot after N million cycles (1M = about a second): vice.sh out.png Mcycles [x64sc options]
out=$1; mc=$2; shift 2; tv=-pal; [ -z "$NTSC" ] || tv=-ntsc; cd "$(dirname "$0")/.." || exit 1
export XDG_DATA_DIRS="/opt/homebrew/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"   # GTK settings, needed by some terminals
# +easyflashcrtwrite: or VICE rewrites the .crt when it exits. exec: callers stop the emulator through this process
exec x64sc -default $tv +easyflashcrtwrite -warp ${SOUND:--sounddev dummy} -VICIIborders 0 -VICIIpalette colodore -VICIIfilter 0 \
  -cartcrt "$CRT" -limitcycles "${mc}000000" -exitscreenshot "$out" "$@" > "$out.log" 2>&1
