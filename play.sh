#!/bin/sh
# Plays a cartridge in VICE: ./play.sh [file.crt]     NTSC=1 ./play.sh: an NTSC machine
export XDG_DATA_DIRS="/opt/homebrew/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"   # GTK settings, needed by some terminals
tv=-pal; ad=commodore-64-ad; [ -z "$NTSC" ] || { tv=-ntsc; ad=$ad-ntsc; }
exec x64sc -default $tv +easyflashcrtwrite -VICIIborders 0 -VICIIpalette colodore -sidenginemodel 256 -cartcrt "${1:-$(dirname "$0")/dist/$ad.crt}"
