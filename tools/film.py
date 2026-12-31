"""A film -> what the C64 player gets.

    film.py film.mp4 [name] [start=0] [seconds=0] [fit=1] [crop=w:h:x:y] [key=value ...]   -> build/<name>.npz, and a preview made only from it: build/<name>_preview.mp4

The picture is 35 x 25 characters (280 x 200 thin pixels) in extended colour mode. The screen is cut into BANDS of rows. For some pictures at a
time ("a set") each band has 64 shapes (number 0 is always solid) and 4 backgrounds. A character is: background, shape, and any of 16 colours on top.
The first picture of a set is prepared in the dark and shown at once. In the others only some characters change. For every character the best
moments to change are found over the whole set, with a price for each byte and each cycle, so that the film fits the cartridge and the C64 is never late.
"""
import itertools, pathlib, subprocess, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, torch
import prepare
from layout import BANDS, BUILD, COLS, EDGES, FPS, HEARD, LEFT, LINES, MOST_SETS, NTSC, PICTURE_BYTES, ROWS, SAMPLES, SET_BYTES, options
from picture import *

FREE = 13750 if NTSC else 16850                                      # cycles for a picture (2 screens) after the VIC, the sound and the changes on the way down: measured with cost.py
PREPARE, FLIP = 64000, 10500                      # to prepare a set, to show it
MOST = 13550 if NTSC else 16650                                      # for the characters of one picture
SHORTEST = 8                                      # pictures in a set: fewer leave too little time to prepare the next one
# start, seconds, crop, fit: which part of the film (0 seconds = to the end). cuts: first pictures of the shots, if they are found wrongly. hold: pictures to rest at the end
# fresh: pictures with the same shapes. faces: how much more they count. face, flat, detail, skin: their light, see picture.light (face: how light at most). grain: dislike of dots in the choice of shapes
o = dict(start=0., seconds=0., crop="", fit=0, cuts="", hold=50, fresh=21, grain=.02, sharp=1.2, radius=1.8, faces=4., face=.55, flat=.4, detail=1.6, skin=1.)
SPACE = 1000                                      # KB for the film on the cartridge, with a little lost at the edges of its banks


def groups(code, col):
    """The characters that differ from one picture to the next, as the C64 draws them -> bytes, cycles for each step"""
    dc = np.diff(code.astype(int), axis=0) != 0; dk = np.diff(col.astype(int), axis=0) != 0; n = len(dc)
    g = (dc | dk).reshape(n, ROWS * COLS // 5, 5); k = dk.reshape(g.shape).any(2); m = g.sum(2); on = m > 0; run = (np.diff(np.pad(on, ((0, 0), (1, 1))).astype(int), axis=1) == -1).sum(1)
    b = (on + m * (1 + k)).sum(1) + run + 20; c = (on * 22 + m * (12 + 12 * k)).sum(1) + run * 26 + 1000
    return b, c


def pick_backgrounds(E, has, w):
    """The 4 backgrounds that together serve these characters best"""
    by = E[:, T(has)].amin(-1); sets = np.array(list(itertools.combinations(range(16), 4))); tot = torch.cat([(by[:, T(s)].amin(2) * w[:, None]).sum(0) for s in np.array_split(sets, 8)])
    return sets[int(tot.argmin())]


def shapes_of(x, w, S, G, op, ol, k, n):
    """k-means on how far up its ramp each pixel is; apart for a top colour that is the lighter and the darker one -> levels, side"""
    lv = torch.cat([(((y[:, :, None] - S[T(op)[q]][:, None]) ** 2).sum(-1) + G[T(op)[q]][:, None]).argmin(-1) for y, q in zip(x.split(2000), k.split(2000))]).float(); up = T(ol)[k]
    even = lv.amax(1) == lv.amin(1); keep = ~(even & ((lv[:, 0] == 0) | (lv[:, 0] == 24))); lv, up, w = lv[keep], up[keep], w[keep]; C, side = [], []
    if len(lv) < 2: return torch.zeros((n, 64), dtype=torch.long, device=DEV), np.ones(n, bool)
    n1 = int(np.clip(round(n * float((up * w).sum() / w.sum())), 0, n))
    for on, m in ((True, n1), (False, n - n1)):
        V, W = lv[up == on], w[up == on]
        if not m: continue
        torch.manual_seed(1); pick = lambda q: V[torch.randint(len(V), (q,), device=DEV)] if len(V) else torch.zeros((q, 64), device=DEV)
        c = pick(m).clone()
        for _ in range(16 if len(V) else 0):
            near = torch.cdist(V, c).min(1).indices; tot = torch.zeros_like(c).index_add_(0, near, V * W[:, None]); cnt = torch.zeros(m, device=DEV).index_add_(0, near, W); c = torch.where(cnt[:, None] > 0, tot / cnt[:, None].clamp(min=1e-6), pick(m))
        C.append(c); side += [on] * m
    return torch.cat(C).round().clamp(0, 24).long(), np.array(side)


class Set:
    """Pictures a..b: shapes, backgrounds, and for each character and each stretch of pictures the best code for each top colour"""
    def __init__(self, X, W, a, b):
        """X, W: the blocks of these pictures, and how much each counts"""
        self.a, self.b = a, b; L = b - a; S, G = T(STEP), T(GRAIN) * o["grain"]; ix = {(int(p), int(q)): k for k, (p, q) in enumerate(PAIRS)}; pair = lambda p, q: ix.get((p, q), ix.get((q, p)))
        has = np.array([[pair(p, c) for c in range(16)] for p in range(16)]); lighter = np.array([[PAIRS[pair(p, c)][0] == p for c in range(16)] for p in range(16)]); rng = np.random.default_rng(1)
        self.shapes = np.zeros((BANDS, 64, 8), np.uint8); self.backs = np.zeros((BANDS, 4), np.uint8); self.span = [(i, j) for i in range(L) for j in range(i, L)]; ns = len(self.span)
        self.err = np.zeros((ns, ROWS * COLS, 16), np.float32); self.what = np.zeros((ns, ROWS * COLS, 16), np.uint8)
        for bd in range(BANDS):
            r0, r1 = EDGES[bd] * COLS, EDGES[bd + 1] * COLS; x = X[:, r0:r1]; w = W[:, r0:r1]; m = r1 - r0; flat = x.reshape(-1, 64, 3); p = w.ravel() / w.sum(); some = T(flat[rng.choice(len(flat), min(6000, len(flat)), replace=False, p=p)]); one = torch.ones(len(some), device=DEV)
            E = torch.cat([(((y[:, :, None, None] - S) ** 2).sum(-1) + G).amin(-1).sum(1) for y in some.split(250)]); back = pick_backgrounds(E, has, one)
            opt = [(q, c) for q in range(4) for c in range(16)]; op = np.array([has[back[q]][c] for q, c in opt]); ol = np.array([lighter[back[q]][c] for q, c in opt])
            C, side = shapes_of(some, one, S, G, op, ol, E[:, T(op)].argmin(1), 63); dots = dizzy(C.cpu().numpy(), seed=1 + bd); bits = np.where(side[:, None], dots, 1 - dots)
            self.shapes[bd, 0] = 255; self.shapes[bd, 1:] = np.packbits(bits.astype(np.uint8), 1); self.backs[bd] = back
            cand = [(k, s) for k in range(64) for s in range(63) if side[s] == ol[k]]; pc, pt = np.array(cand).T; fg = np.array([opt[k][1] for k in pc]); code = np.array([opt[k][0] for k in pc]) * 64 + pt + 1
            fg = np.r_[np.arange(16), fg]; code = np.r_[np.zeros(16, int), code]; order = np.argsort(fg, kind="stable"); fg, code = fg[order], code[order]; at = np.r_[np.searchsorted(fg, range(16)), len(fg)]; codes = T(code)
            on = T(np.concatenate([np.ones((1, 64), int), bits])[code & 63] > 0)[..., None]; F = seen(torch.where(on, PAINT[T(fg)][:, None], PAINT[T(back[code >> 6])][:, None])); FF = (F ** 2).sum(1)          # the dots as they are, not the colour they stand for
            v = seen(linear(T(x))); cum = torch.cat([torch.zeros_like(v[:1]), v.cumsum(0)]); sq = (v ** 2).sum(2); sqc = torch.cat([torch.zeros_like(sq[:1]), sq.cumsum(0)]); wt = T(w.mean(0))
            for k0 in range(0, ns, 24):
                sp = self.span[k0:k0 + 24]; i, j = T([s[0] for s in sp]), T([s[1] + 1 for s in sp]); y = cum[j] - cum[i]; n = (j - i).float()
                sc = (FF[None] * n[:, None])[:, None] - 2 * (y @ F.T) + (sqc[j] - sqc[i])[..., None]; e, q = zip(*[sc[..., at[c]:at[c + 1]].min(-1) for c in range(16)])
                self.err[k0:k0 + 24, r0:r1] = (torch.stack(e, -1) * wt[None, :, None]).cpu().numpy(); self.what[k0:k0 + 24, r0:r1] = torch.stack([codes[at[c] + q[c]] for c in range(16)], -1).cpu().numpy()

    def solve(self, price, slow):
        """price: for a byte. slow [pictures]: for a cycle -> codes, colours for each picture. Exact for each character by itself"""
        L = self.b - self.a; N = ROWS * COLS; r = np.arange(N); place = np.zeros((L, L), int); place[tuple(np.array(self.span).T)] = range(len(self.span))
        via, frm = np.zeros((L, N, 16), np.int16), np.zeros((L, N, 16), np.int8); enter, before, done = [0], [0], None          # what it costs to begin anew in picture i, and with which colour the one before ends
        for j in range(L):
            if j:
                same = done + price * 1.5 + slow[j] * 19; k = done.argmin(1); other = done[r, k][:, None] + price * 2.5 + slow[j] * 33; stay = same <= other; enter.append(np.where(stay, same, other)); before.append(np.where(stay, np.arange(16), k[:, None]))
            best = np.full((N, 16), np.inf, np.float32)
            for i in range(j + 1): e = self.err[place[i, j]] + enter[i]; m = e < best; np.copyto(best, e, where=m, casting="same_kind"); np.copyto(via[j], i, where=m)
            for i in range(1, j + 1): np.copyto(frm[j], before[i], where=via[j] == i, casting="unsafe")
            done = best
        code, col = np.zeros((L, N), np.uint8), np.zeros((L, N), np.uint8); c = done.argmin(1); end = np.full(N, L - 1); i = via[-1, r, c]
        for t in range(L - 1, -1, -1):
            code[t] = self.what[place[i, end], r, c]; col[t] = c; go = (i == t) & (t > 0); c = np.where(go, frm[end, r, c], c); end = np.where(go, t - 1, end); i = np.where(go, via[end, r, c], i)
        return code, col

    def fit(self, price):
        """Dearer cycles until every picture can be drawn in time -> codes, colours, bytes, cycles"""
        L = self.b - self.a; slow = np.zeros(L); own = np.zeros(L); whole = 0.; room = L * FREE - PREPARE - FLIP
        for _ in range(30 if room > 0 else 0):
            code, col = self.solve(price, slow); b, c = groups(code, col); late = c / MOST; tot = c.sum() / room
            if late.max(initial=0) <= 1 and tot <= 1: return code, col, b, c
            if tot > 1: whole = max(whole, 2e-4) * min(tot, 1.6) ** 3 * 1.06
            own[1:] = np.where(late > 1, np.maximum(own[1:], 2e-4) * np.clip(late, 1, 1.6) ** 3 * 1.1, own[1:]); slow = own + whole
        raise SystemExit(f"pictures {self.a} to {self.b} are too much for the C64")


def split(cut):
    """Shots -> where the sets begin, and the end. Longer sets than asked for if the player's table would be full"""
    for fresh in range(max(SHORTEST, o["fresh"]), 1000):
        out = sorted({int(q) for a, b in zip(cut[:-1], cut[1:]) for q in np.linspace(a, b, max(1, min(round((b - a) / fresh), (b - a) // SHORTEST)) + 1).round()})
        if len(out) - 1 <= MOST_SETS: return out
    raise SystemExit(f"more than {MOST_SETS} shots: take a shorter part with seconds=")


def pictures(shapes, backs, starts, code, col):
    """Only from what is stored -> 200 x 320 colour numbers"""
    s = -1; band = np.repeat(np.arange(BANDS), np.diff(EDGES) * COLS)
    for f in range(len(code)):
        while s + 1 < len(starts) and f >= starts[s + 1]: s += 1
        bits = np.unpackbits(shapes[s][band, code[f] & 63], axis=1); px = np.where(bits, col[f][:, None], backs[s][band, code[f] >> 6][:, None]); im = np.zeros((200, 320), np.uint8); im[:, LEFT:LEFT + 8 * COLS] = px.reshape(ROWS, COLS, 8, 8).transpose(0, 2, 1, 3).reshape(200, -1); yield im


def preview(name, frames, q):
    p = BUILD / f"{name}_preview"
    if NTSC: q = q.reshape(-1, SAMPLES)[:, np.minimum(np.arange(LINES) // 2, HEARD - 1)].ravel()          # each line's
    (q.astype(np.float32) / 15 * 1.6 - .8).astype("<f4").tofile(f"{p}.f32")
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x200", "-r", str(FPS), "-i", "-", "-f", "f32le", "-ar", str(prepare.RATE), "-ac", "1", "-i", f"{p}.f32",
        "-vf", "scale=1200:800:flags=neighbor", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-b:a", "160k", "-shortest", f"{p}.mp4"], stdin=subprocess.PIPE)
    for f in frames: ff.stdin.write(f.tobytes())
    ff.stdin.close(); ff.wait(); pathlib.Path(f"{p}.f32").unlink()


def encode(v, face, snd, cut, name):
    """v [pictures, 200, 320, 3], face [pictures, 25, 40], snd: 2 x SAMPLES for each, cut: first pictures of the shots and the end"""
    t0 = time.time(); n = len(v); W = 1 + o["faces"] * ((face[:, :, 2:37] + face[:, :, 3:38]) / 2).reshape(n, -1).astype(np.float32); face = steady(face, cut); tone = lightness(np.array([own(v[f], mask(face[f])) if face[f].max() > .3 else np.nan for f in range(n)]), cut, o["face"]); cut = split(cut); room = SPACE - ((n + o["hold"]) * PICTURE_BYTES + (len(cut) - 1) * SET_BYTES) / 1024
    def cells(f): return light(v[f], mask(face[f]), o, tone[f])[:, LEFT:LEFT + 8 * COLS].reshape(25, 8, COLS, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 64, 3)
    with ThreadPoolExecutor(8) as ex:
        sets, first = [], []
        for a, b in zip(cut[:-1], cut[1:]): sets.append(Set(np.stack(list(ex.map(cells, range(a, b)))), W[a:b], a, b)); first.append(ex.submit(sets[-1].fit, 0.))
        print(f"{len(sets)} sets of shapes, {time.time() - t0:.0f} s", flush=True); lo, hi, best = 0., 0., None; got = [q.result() for q in first]        # the lowest price at which the film fits
        while True:
            p = hi if best is None else (lo + hi) / 2; got = got or list(ex.map(lambda s: s.fit(p), sets)); kb = sum(g[2].sum() for g in got) / 1024; print(f"price {p:.4f}: pictures {kb:.0f} KB of {room:.0f}, {time.time() - t0:.0f} s", flush=True)
            if kb <= room: hi, best = p, got
            elif best is None: lo, hi = p, max(.1, hi * 3)
            else: lo = p
            got = None
            if best is not None and hi - lo < .004 + .03 * hi: break
            if hi > 30: raise SystemExit("the film does not fit: take a shorter part with seconds=")
    code, col = (np.concatenate([g[k] for g in best]) for k in (0, 1)); code, col = (np.concatenate([q, np.repeat(q[-1:], o["hold"], 0)]) for q in (code, col)); snd = np.r_[snd, np.full(o["hold"] * 2 * SAMPLES, 8, np.uint8)]
    shapes, backs, starts = np.stack([s.shapes for s in sets]), np.stack([s.backs for s in sets]), np.array(cut[:-1]); np.savez_compressed(BUILD / f"{name}.npz", code=code, col=col, shapes=shapes, backs=backs, starts=starts, sound=snd); some = []
    def shown():
        for f, p in enumerate(pictures(shapes, backs, starts, code, col)):
            im = PALETTE_RGB[p]; some.append((im, v[f])) if f < n and f % 11 == 5 else None; yield im
    preview(name, shown(), snd); print(f"{name}: {n / FPS:.1f} s of film; difference close/normal/far {np.round(difference(some), 2)}, busiest picture {max(g[3].max(initial=0) for g in best):.0f} cycles of {MOST}, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    (path, *name), o = options(o, __doc__); path = pathlib.Path(path); name = name[0] if name else path.stem
    if not path.is_file(): raise SystemExit(f"no such film: {path}")
    BUILD.mkdir(parents=True, exist_ok=True); seconds = prepare.part(path, o["start"], o["seconds"]); v = prepare.pictures(path, o["start"], seconds, o["crop"], o["fit"])
    try: cut = [0] + sorted(int(c) for c in o["cuts"].split(",") if int(c)) + [len(v)] if o["cuts"] else prepare.shots(v)
    except ValueError: raise SystemExit("cuts= is a list of picture numbers: 98,160,235")
    if min(np.diff(cut)) < SHORTEST: raise SystemExit(f"cuts= must be at least {SHORTEST} pictures apart, and inside the {len(v)} pictures of the film")
    face = prepare.faces(v); print(f"{len(v)} pictures, shots begin at {cut[:-1]}, faces in {(face.max((1, 2)) > .3).mean():.0%} of them", flush=True)
    encode(v, face, prepare.sound(path, o["start"], len(v)), cut, name)
