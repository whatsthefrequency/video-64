"""What the encoder, the cartridge, the player and the checks must agree on.   layout.py -> the same for the assembler (build/layout.inc, by cart.sh)"""
import pathlib, sys
ROOT = pathlib.Path(__file__).parent.parent
COLS, ROWS, LEFT = 35, 25, 20                     # characters, and pixels to the left of them
EDGES = [0, 4, 8, 12, 17, 21, 25]; BANDS = 6      # rows where shapes and backgrounds change
SLOTS = [0, 1, 4, 5, 6, 7]                        # where in the VIC's 16 KB the shapes of each band are, in 2 KB: 2 and 3 show the character ROM
SAMPLES, PERIOD = 156, 126                        # sound in a frame, and cycles between: 2 lines
START_AT = 87                                     # the sample the clock starts with, in a frame of silence
HEAD = 4                                          # of a picture's record: next one (bank, low, high), 1 = shows a new set
PICTURE_BYTES = HEAD + SAMPLES                    # before the characters that change
SET_BYTES = BANDS * 4 + BANDS * 63 * 8 + 2 * ROWS * COLS
MOST_SETS = 63                                    # in the player's table
ONCE, FILM, TABLE = 0x0E00, 0x1100, 0x1F00        # bank 0: the program, its part that runs only once, room for film, the tables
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
    for k in ("SAMPLES", "PERIOD", "START_AT", "HEAD", "PICTURE_BYTES", "ONCE", "TABLE", "LOG", "LOG_END"): print(f"{k} = {globals()[k]}")
    for n, r in enumerate(EDGES): print(f"EDGE_{n} = {r}")
    for n, s in enumerate(SLOTS): print(f"SLOT_{n} = {s}")
