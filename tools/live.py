"""Plays the cartridge in VICE and compares it with the encoder.   live.py name [shots=20] [parts=6] [rounds=2]   (fails if anything differs)

After every picture: codes, colours, shapes and backgrounds in the C64's memory. For some pictures also the screen, pixel by pixel. And how much time was left.
The film starts again at its end: that is checked too. It is cut in parts, each checked by an emulator of its own.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from clock import labels, start
from film import pictures
from layout import ABOVE, BUILD, COLS, HEARD, LOG, LOG_END, ROWS, SLOTS, options


def wide(x):
    """35 columns -> the 40 of the screen"""
    e = np.zeros((ROWS, 40), np.uint8); e[:, 2:2 + COLS] = x.reshape(ROWS, COLS); return e


def check(name, z, a, b, shots, out):
    """Pictures a..b (after the last one the film goes on with the first), screens of some of them in the folder out -> what is wrong, time left after each picture, late ones, screens compared"""
    L = labels(); n = len(z["code"]); bad = []; p, m = start(name); seen = 0; where = np.searchsorted(z["starts"], range(n), "right") - 1; tmp = out / f"m{a}.bin"; look = set(np.linspace(a, b - 1, shots).astype(int).tolist()); idle, late, f = None, -1, a; colour = {}
    def mem(bank, lo, hi): m.cmd(f"bank {bank}"); m.cmd(f'bsave "{tmp}" 0 {lo:04x} {hi:04x}'); return np.fromfile(tmp, np.uint8)
    try:
        m.cmd(f"break exec ${L['now']:04x}"); m.cmd(f"ignore 1 {a + 1:x}")            # there picture f has been drawn, and f + 1 is about to be
        for f in range(a, b):
            m.go(); zp = mem("ram", 2, 0x23); g = lambda q: int(zp[L[q] - 2])
            if (f % 128) * 2 + 2 & 255 != g("frame"): bad.append((f, "frame", g("frame")))
            q = f % n; s = where[q]; turned = (f + 1) % n in z["starts"]; base = 0x8000 if g("shown") ^ turned else 0x4000      # the next set is shown already
            if (f // n * len(z["starts"]) + s) % 2 != g("shown") ^ turned: bad.append((f, "set"))
            scr = mem("ram", base + 0x400, base + 0x7E7).reshape(25, 40); col = mem("io", 0xD800, 0xDBE7).reshape(25, 40) & 15; e, k = wide(z["code"][q]), wide(z["col"][q])
            if (scr != e).any() or (col != k).any(): bad.append((f, "characters", int((scr != e).sum()), int((col != k).sum())))
            vic = mem("ram", base, base + 0x3FFF); got = np.stack([vic[k * 2048:k * 2048 + 512].reshape(64, 8) for k in SLOTS])
            if (got != z["shapes"][s]).any(): bad.append((f, "shapes"))
            if f in look:
                m.cmd(f'screenshot "{out}/{f:03d}.png" 2'); im = np.asarray(Image.open(out / f"{f:03d}.png").convert("RGB")).astype(int); want = next(pictures(z["shapes"][s:s + 1], z["backs"][s:s + 1], [0], z["code"][q:q + 1], z["col"][q:q + 1])).astype(int); seen += 1
                im = im[ABOVE:ABOVE + 200, 32:352]; key = im[..., 0] * 65536 + im[..., 1] * 256 + im[..., 2]; d = np.zeros(key.shape, bool)      # VICE saves its own shades of the 16 colours
                for u in np.unique(key): d[key == u] |= want[key == u] != colour.setdefault(int(u), int(np.bincount(want[key == u]).argmax()))
                if d.any(): bad.append((f, "screen", int(d.sum()), "rows", sorted(set(np.nonzero(d)[0] // 8))[:9], "columns", int(np.nonzero(d)[1].min()), int(np.nonzero(d)[1].max())))
        idle = mem("ram", LOG, min(LOG + b, LOG_END) - 1); late = g("late")
    except (TimeoutError, OSError) as e: bad.append((f, "stopped", str(e)))
    finally: p.kill(); p.wait(); tmp.unlink(missing_ok=True)
    return bad, idle, late, seen


def folder(name):
    """An empty one for screens, in build/"""
    d = BUILD / name; d.mkdir(exist_ok=True); [q.unlink() for q in d.glob("*.png")]; return d


if __name__ == "__main__":
    (name, *_), o = options(dict(shots=20, parts=6, rounds=2), __doc__); out = folder(f"live_{name}"); z = dict(np.load(BUILD / f"{name}.npz")); n = len(z["code"]) * o["rounds"] - 1; edge = np.unique(np.linspace(0, n, o["parts"] + 1).astype(int))
    with ThreadPoolExecutor(o["parts"]) as ex: r = list(ex.map(lambda q: check(name, z, *q, max(1, o["shots"] // o["parts"]), out), zip(edge[:-1], edge[1:])))
    bad = [b for q in r for b in q[0]]; idle, late = r[-1][1:3]; print(f"{n} pictures ({o['rounds']} rounds), {sum(q[3] for q in r)} screens compared; wrong: {len(bad)}"); [print("  ", *b) for b in bad[:12]]
    if idle is not None: print(f"late: {late}; time left in 1/{HEARD} frame: least {idle.min()} (picture {idle.argmin()}), 5% {np.percentile(idle, 5):.0f}, middle {np.median(idle):.0f}")
    sys.exit(bool(bad or late))
