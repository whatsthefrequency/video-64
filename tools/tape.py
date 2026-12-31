"""Freeze, back and forward in VICE, against the encoder: tape.py name   (fails if anything differs)

Where the program has read the keys, others are put in their place. After every step: codes, colours, shapes, the sound that comes next, and which sets it goes to.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from clock import labels, start
from film import pictures
from layout import ABOVE, BUILD, COLS, HEARD, SAMPLES, SLOTS, options
from live import folder, wide
LEFT, RIGHT, FIRE = 4, 8, 16


class Tape:
    def __init__(self, name, out, tag):
        self.z = dict(np.load(BUILD / f"{name}.npz")); self.st = self.z["starts"].tolist(); self.n = len(self.z["code"]); self.L = labels(); self.tmp = out / f"{tag}.bin"; self.out, self.tag = out, tag; self.bad = []; self.f = 0; self.frozen = False; self.held = 0; self.said = []
        for _ in range(4):                        # now and then VICE misses its first command
            self.p, self.m = start(name)
            try: self.m.cmd(f"break exec ${self.L['pressed']:04x}"); self.m.go(); return          # picture 0 is there
            except TimeoutError: self.p.kill(); self.p.wait()
        raise SystemExit("VICE does not answer")
    def mem(self, bank, lo, hi): self.m.cmd(f"bank {bank}"); self.m.cmd(f'bsave "{self.tmp}" 0 {lo:04x} {hi:04x}'); return np.fromfile(self.tmp, np.uint8)
    def var(self, k): return int(self.mem("ram", self.L[k], self.L[k])[0])
    def set(self, f): return int(np.searchsorted(self.st, f, "right")) - 1
    def press(self, keys):
        """One round of the main loop with these keys -> the frames it took"""
        t = self.var("frame"); s = self.set(self.f); new = keys & ~self.held; self.held = keys; self.frozen ^= bool(new & FIRE); quiet = True
        if keys & LEFT: far = min(self.f - self.st[s], 255); self.f = self.st[s if far >= 4 else max(0, s - 1)]
        elif keys & RIGHT: self.f = self.st[(s + 1) % len(self.st)]
        elif not self.frozen: self.f = (self.f + 1) % self.n; quiet = False
        self.m.cmd(f"r y = {keys:02x}"); self.m.go(); self.look(quiet); return (self.var("frame") - t) % 256
    def look(self, quiet):
        z, f, s = self.z, self.f, self.set(self.f); base = 0x8000 if self.var("shown") else 0x4000; scr = self.mem("ram", base + 0x400, base + 0x7E7).reshape(25, 40); col = self.mem("io", 0xD800, 0xDBE7).reshape(25, 40) & 15; vic = self.mem("ram", base, base + 0x3FFF)
        w = []; (scr != wide(z["code"][f])).any() and w.append("characters"); (col != wide(z["col"][f])).any() and w.append("colours"); (np.stack([vic[k * 2048:k * 2048 + 512].reshape(64, 8) for k in SLOTS]) != z["shapes"][s]).any() and w.append("shapes")
        ring = self.mem("ram", 0xC000, 0xC3FF).reshape(4, 256)[:, :HEARD]; want = np.full((2, HEARD), 8) if quiet else z["sound"].reshape(-1, 2, SAMPLES)[f][:, :HEARD]; two = self.var("frame") & 2; now = ring[two:two + 2] & 15
        if (now != want).any() and not (ring[2 - two:4 - two] & 15 == want).all(): w.append("sound")
        if w: self.bad.append((self.tag, "picture", f, *w))
    def screen(self, name, still):
        """A picture of the screen. still: all but the word must be right"""
        q = self.out / f"{self.tag}_{name}.png"; self.m.cmd(f'screenshot "{q}" 2')
        if not still: return
        im = np.asarray(Image.open(q).convert("RGB")).astype(int)[ABOVE:ABOVE + 200, 32:352]; z, s = self.z, self.set(self.f); want = next(pictures(z["shapes"][s:s + 1], z["backs"][s:s + 1], [0], z["code"][self.f:self.f + 1], z["col"][self.f:self.f + 1])).astype(int); key = im @ np.array([65536, 256, 1]); key, want = key[32:], want[32:]; d = np.zeros(key.shape, bool)
        for u in np.unique(key): d |= (key == u) & (want != np.bincount(want[key == u]).argmax())
        if d.any(): self.bad.append((self.tag, "screen", self.f, int(d.sum()), "rows", sorted(set(np.nonzero(d)[0] // 8 + 4))))


def back(t):
    [t.press(0) for _ in range(75)]; took = [t.press(LEFT) for _ in range(3)]; t.screen("rew", False); took += [t.press(LEFT) for _ in range(5)]; at = t.f; [t.press(0) for _ in range(30)]; t.said.append(f"back: {took} frames for each set, at the beginning it stays at picture {at}")
def forward(t):
    [t.press(0) for _ in range(3)]; took = [t.press(RIGHT) for _ in range(4)]; t.screen("ff", False); a = t.f; [t.press(0) for _ in range(40)]; took += [t.press(RIGHT) for _ in range(len(t.st) - 4)]; b = t.f; [t.press(0) for _ in range(25)]; t.said.append(f"forward: {sum(took) / len(took):.1f} frames for each set, {t.n / (sum(took) / 2):.1f} times as fast as the film; past the end to picture {b}")
def freeze(t):
    [t.press(0) for _ in range(20)]
    for k in range(4): t.press(FIRE); took = [t.press(FIRE if k % 2 else 0) for _ in range(5)]; t.screen(f"pause{k}", True); t.press(0); t.press(FIRE); [t.press(0) for _ in range(11)]         # around a new set too
    t.press(FIRE); t.press(0); t.press(RIGHT); t.press(RIGHT); [t.press(0) for _ in range(4)]; assert t.frozen; t.press(LEFT); t.press(0); t.screen("pause_moved", True); t.press(FIRE); [t.press(0) for _ in range(30)]; t.said.append(f"freeze: {took} frames for each round")
def run(name, job, out):
    t = Tape(name, out, job.__name__)
    try: job(t)
    except (TimeoutError, OSError) as e: t.bad.append((t.tag, "stopped", t.f, str(e)))
    finally: t.p.kill(); t.p.wait(); t.tmp.unlink(missing_ok=True)
    return t


if __name__ == "__main__":
    (name, *_), o = options({}, __doc__); out = folder(f"tape_{name}")
    with ThreadPoolExecutor(3) as ex: r = list(ex.map(lambda j: run(name, j, out), (back, forward, freeze)))
    for t in r: print(*t.said, sep="\n"); [print("  WRONG", *b) for b in t.bad[:8]]
    print("wrong:", sum(len(t.bad) for t in r)); sys.exit(any(t.bad for t in r))
