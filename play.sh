#!/bin/sh
# Plays a cartridge in VICE: ./play.sh [file.crt]
export XDG_DATA_DIRS="/opt/homebrew/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"   # GTK settings, needed by some terminals
exec x64sc -default -pal +easyflashcrtwrite -VICIIborders 0 -VICIIpalette colodore -sidenginemodel 256 -cartcrt "${1:-$(dirname "$0")/dist/commodore-64-ad.crt}"
