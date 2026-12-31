"""PAUSE, REW and FF as an old video recorder writes them, and its noise: words.py out.bin   -> 10 sprites"""
import sys
import numpy as np
LETTERS = dict(P="11110 10001 10001 11110 10000 10000 10000", A="01110 10001 10001 11111 10001 10001 10001", U="10001 10001 10001 10001 10001 10001 01110", S="01111 10000 10000 01110 00001 00001 11110",
    E="11111 10000 10000 11110 10000 10000 11111", R="11110 10001 10001 11110 10100 10010 10001", W="10001 10001 10001 10101 10101 11011 10001", F="11111 10000 10000 11110 10000 10000 10000")
LETTERS |= {"<": "00001 00011 00111 01111 00111 00011 00001", ">": "10000 11000 11100 11110 11100 11000 10000", " ": " ".join(["000"] * 7)}


def word(t):
    """-> 21 x 72 dots, each dot of a letter 2 x 2"""
    a = np.concatenate([np.pad([[int(d) for d in r] for r in LETTERS[c].split()], ((0, 0), (0, 1))) for c in t], 1).repeat(2, 0).repeat(2, 1); out = np.zeros((21, 72), np.uint8); out[3:17, :a.shape[1]] = a; return out


def noise():
    """Short dashes on a few lines"""
    g = np.random.default_rng(4); out = np.zeros((21, 24), np.uint8)
    for y in g.choice(21, 9, replace=False):
        for x in g.integers(0, 24, 2): out[y, x:x + g.integers(2, 9)] = 1
    return out


sprites = [w[:, x:x + 24] for w in map(word, ("PAUSE", "REW <<", "FF >>")) for x in (0, 24, 48)] + [noise()]
if __name__ == "__main__": open(sys.argv[1], "wb").write(b"".join(np.packbits(s, 1).tobytes() + b"\0" for s in sprites))
