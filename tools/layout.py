"""What the encoder, the cartridge, the player and the checks must agree on.   layout.py -> the same for the assembler (build/layout.inc, by cart.sh)"""
import os, pathlib, sys
ROOT = pathlib.Path(__file__).parent.parent; NTSC = bool(os.environ.get("NTSC")); BUILD = ROOT / "build/ntsc" if NTSC else ROOT / "build"
COLS, ROWS, LEFT = 35, 25, 20                     # characters, and pixels to the left of them
EDGES = [0, 4, 8, 12, 17, 21, 25]; BANDS = 6      # rows where shapes and backgrounds change
SLOTS = [0, 1, 4, 5, 6, 7]                        # where in the VIC's 16 KB the shapes of each band are, in 2 KB: 2 and 3 show the character ROM
# sound in a frame, and cycles between: 2 lines. The sample the clock starts with, in a frame of silence. Pictures a second. How many lines above the picture VICE shows
# NTSC has 263 lines, an odd number: 131 samples, and 3 lines after the last one. The player takes them 6 at a time, so there is one more that is never heard
SAMPLES, HEARD, PERIOD, LINES, START_AT, FPS, ABOVE = (132, 131, 130, 263, 62, 1022727 / (65 * 263 * 2), 23) if NTSC else (156, 156, 126, 312, 87, 25, 35)
FIRST = START_AT - 34                             # the sample two lines before the end of band b is this + 4 x its last row
HEAD = 7                                          # of a picture's record: next one (bank, low, high), 1 = shows a new set, the one before (bank, low, high)
PICTURE_BYTES = HEAD + SAMPLES                    # before the characters that change
SET_BYTES = BANDS * 4 + 3 + BANDS * 63 * 8 + 2 * ROWS * COLS
ONCE_PAGES, VIDEO_PAGES = 6, 3                     # of 256 bytes: copied to $7200 and $7a00
MOST_SETS = 63                                    # in the player's table
ONCE, VIDEO, FILM, TABLE = 0x0E00, 0x1400, 0x1700, 0x1F00        # bank 0: the program, its part that runs only once and the sprites, what rewinds, room for film, the tables
LOG, LOG_END = 0x6200, 0x6800                     # time left after each picture, in the C64's memory: between the shapes of two bands
SECONDS = 50                                      # the longest film: then its pictures get about as many bytes as they need at least


def options(defaults, doc):
    """name key=value ... -> [name, ...], defaults with the new values"""
    names, o = [], dict(defaults)
    for a in sys.argv[1:]:
        k, eq, x = a.partition("=")
        if not eq or pathlib.Path(a).is_file(): names.append(a); continue
        if k not in o: raise SystemExit(f"{k}? One of: {', '.join(o)}")
        try: o[k] = type(o[k])(x)
        except ValueError: raise SystemExit(f"{a}? {k} is a number")
    if not names: raise SystemExit(doc)
    return names, o


if __name__ == "__main__":
    print(f"NTSC = {int(NTSC)}")
    for k in ("SAMPLES", "HEARD", "PERIOD", "START_AT", "FIRST", "HEAD", "PICTURE_BYTES", "ONCE", "ONCE_PAGES", "VIDEO", "VIDEO_PAGES", "TABLE", "LOG", "LOG_END"): print(f"{k} = {globals()[k]}")
    for n, r in enumerate(EDGES): print(f"EDGE_{n} = {r}")
    for n, s in enumerate(SLOTS): print(f"SLOT_{n} = {s}")
