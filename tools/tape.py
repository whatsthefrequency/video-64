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
        self.z = dict(np.load(BUILD / f"{name}.npz")); self.st = self.z["starts"].tolist(); self.n = len(self.z["code"]); self.L = labels(); self.tmp = out / f"{tag}.bin"; self.out, self.tag = out, tag; self.bad = []; self.f = 0; self.frozen = False; self.held = 0; self.said = []; self.way = None; self.at = 0
        for _ in range(4):                        # now and then VICE misses its first command
            self.p, self.m = start(name)
            try: self.m.cmd(f"break exec ${self.L['pressed']:04x}"); self.m.go(); self.m.cmd(f"break exec ${self.L['early']:04x}"); return          # picture 0 is there
            except TimeoutError: self.p.kill(); self.p.wait()
        raise SystemExit("VICE does not answer")
    def mem(self, bank, lo, hi): self.m.cmd(f"bank {bank}"); self.m.cmd(f'bsave "{self.tmp}" 0 {lo:04x} {hi:04x}'); return np.fromfile(self.tmp, np.uint8)
    def var(self, k): return int(self.mem("ram", self.L[k], self.L[k])[0])
    def set(self, f): return int(np.searchsorted(self.st, f, "right")) - 1
    def press(self, keys):
        """One round of the main loop with these keys -> the frames it took"""
        t, due = self.var("frame"), self.var("target"); s = self.set(self.f); new = keys & ~self.held; self.held = keys; self.frozen ^= bool(new & FIRE); quiet = True
        way = -1 if keys & LEFT else 1 if keys & RIGHT else 0; last = len(self.st)
        if way and way != self.way: self.at = self.f + 1 if way < 0 else (self.f + 1) % self.n; self.f = self.st[(s + 1) % last if way > 0 else s if self.f - self.st[s] >= 4 else max(0, s - 1)]
        elif way > 0: self.f = self.st[(self.set(self.at) + 1) % last]             # the picture follows the sound
        elif way: self.f = self.st[min(s, self.set(self.at))]
        elif not self.frozen: self.f = (self.f + 1) % self.n; quiet = False
        self.way = way
        self.m.cmd(f"r y = {keys:02x}"); self.m.go()
        if int(self.m.regs()[0][2:], 16) != self.L["pressed"]: raise OSError(f"the sound lost its place on the screen, line {self.m.regs()[-3]}")
        took = (self.var("frame") - t) % 256
        self.look([self.fast(way) for _ in range((self.var("target") - due) % 256 // 2)][-1] if way else np.full((2, HEARD), 8) if quiet else self.z["sound"].reshape(-1, 2, SAMPLES)[self.f][:, :HEARD]); return took
    def fast(self, way):
        """The next 4 pictures of sound, every 4th sample, from self.at on: back from there to the beginning of the film, forward round its end"""
        out = []
        for _ in range(4):
            if way < 0: self.at -= 1
            out.append(self.z["sound"].reshape(-1, 2, SAMPLES)[self.at][:, ::4].ravel()[::way] if self.at >= 0 else np.full(SAMPLES // 2, 8)); self.at = max(self.at, 0) if way < 0 else (self.at + 1) % self.n
        return np.concatenate(out).reshape(2, SAMPLES)[:, :HEARD]
    def look(self, want):
        z, f, s = self.z, self.f, self.set(self.f); base = 0x8000 if self.var("shown") else 0x4000; scr = self.mem("ram", base + 0x400, base + 0x7E7).reshape(25, 40); col = self.mem("io", 0xD800, 0xDBE7).reshape(25, 40) & 15; vic = self.mem("ram", base, base + 0x3FFF)
        w = []; (scr != wide(z["code"][f])).any() and w.append("characters"); (col != wide(z["col"][f])).any() and w.append("colours"); (np.stack([vic[k * 2048:k * 2048 + 512].reshape(64, 8) for k in SLOTS]) != z["shapes"][s]).any() and w.append("shapes")
        ring = self.mem("ram", 0xC000, 0xC3FF).reshape(4, 256)[:, :HEARD]; two = self.var("frame") & 2; now = ring[two:two + 2] & 15
        if (now != want).any() and not (ring[2 - two:4 - two] & 15 == want).all(): w.append("sound")
        if w: self.bad.append((self.tag, "picture", f, *w))
    def screen(self, name, still):
        """A picture of the screen. still: all but the word must be right"""
        q = self.out / f"{self.tag}_{name}.png"; self.m.cmd(f'screenshot "{q}" 2')
        if not still: return
        im = np.asarray(Image.open(q).convert("RGB")).astype(int)[ABOVE:ABOVE + 200, 32:352]; z, s = self.z, self.set(self.f); want = next(pictures(z["shapes"][s:s + 1], z["backs"][s:s + 1], [0], z["code"][self.f:self.f + 1], z["col"][self.f:self.f + 1])).astype(int); key = im @ np.array([65536, 256, 1]); key, want = key[32:], want[32:]; d = np.zeros(key.shape, bool)
        for u in np.unique(key): d |= (key == u) & (want != np.bincount(want[key == u]).argmax())
        if d.any(): self.bad.append((self.tag, "screen", self.f, int(d.sum()), "rows", sorted(set(np.nonzero(d)[0] // 8 + 4))))


def hold(t, key, until):
    """-> pictures of film gone by for each picture's time"""
    a = t.f; k = 0; gone = 0
    while not until() or not k: f = t.f; k += t.press(key); gone += (t.f - f) % t.n if key == RIGHT else f - t.f
    return f"{gone / (k / 2):.1f} times as fast as the film"
def back(t):
    [t.press(RIGHT) for _ in range(12)]; [t.press(0) for _ in range(12)]; [t.press(LEFT) for _ in range(3)]; t.screen("rew", False); s = hold(t, LEFT, lambda: t.f == 0); [t.press(LEFT) for _ in range(12)]; at = t.f; [t.press(0) for _ in range(30)]; t.press(LEFT); t.press(RIGHT); t.press(LEFT); t.press(0); t.said.append(f"back: {s}; at the beginning it stays at picture {at}")
def forward(t):
    [t.press(0) for _ in range(3)]; [t.press(RIGHT) for _ in range(4)]; t.screen("ff", False); [t.press(0) for _ in range(40)]; s = hold(t, RIGHT, lambda: t.f == t.st[-1])
    while t.f != t.n - 1: t.press(0)
    [t.press(LEFT) for _ in range(4)]; hold(t, RIGHT, lambda: t.f < t.st[3]); b = t.f; [t.press(0) for _ in range(25)]; t.said.append(f"forward: {s}; past the end to picture {b}")
def freeze(t):
    [t.press(0) for _ in range(20)]
    for k in range(4): t.press(FIRE); took = [t.press(FIRE if k % 2 else 0) for _ in range(5)]; t.screen(f"pause{k}", True); t.press(0); t.press(FIRE); [t.press(0) for _ in range(11)]         # around a new set too
    t.press(FIRE); t.press(0); t.press(RIGHT); t.press(RIGHT); [t.press(0) for _ in range(4)]; assert t.frozen; t.press(LEFT); t.press(0); t.press(0); t.screen("pause_moved", True); t.press(FIRE); [t.press(0) for _ in range(30)]; t.said.append(f"freeze: {took} frames for each round")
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
