"""Puts the film on the cartridge.   mkcrt.py name   build/<name>.npz + sound + programs -> build/<name>.crt

EasyFlash: 64 banks of 16 KB, seen at $8000. Bank 0: 4 KB of program, the tables at $9f00, and the start-up code in its second half.
A set: 24 backgrounds, low, high, bank of its first picture (to go back and forward), 6 x 63 shapes, 875 codes, 875 colours. A picture: bank, low, high of the next one, 1 = shows a new set, bank, low, high of the one before, the sound for two
frames (the first one in the low halves), and the characters that change: see draw_rom in src/main.s.
Nothing goes over the edge of a bank. "decode" reads it all back and "main" checks that against the encoder.
"""
import struct, sys
import numpy as np
from layout import BUILD, COLS, FILM, HEAD, MOST_SETS, ONCE, PICTURE_BYTES, ROWS, SAMPLES, SET_BYTES, TABLE, VIDEO
ROOM = {0: (FILM, TABLE), **{b: (0, 0x4000) for b in range(1, 64)}}


def changes(c0, k0, c1, k1):
    """From one picture to the next -> bytes"""
    out = bytearray(); on = np.zeros((25, 8), int); dc = (c0 != c1).reshape(25, 7, 5); dk = (k0 != k1).reshape(25, 7, 5); bits = 1 << np.arange(5)
    kind = dk.any(2); m = (dc | dk) @ bits; what = np.where(m > 0, m + 32 * kind, 0); on[:, :7] = what; on = on.ravel(); at = 0; c1, k1 = c1.reshape(25, 7, 5), k1.reshape(25, 7, 5)
    for sec in range(4):
        g = sec * 51; end = min(200, g + 51); skip = 0
        for q in range(g, end):
            w = int(on[q])
            if not w: skip += 1; continue
            if skip: out.append((64 + skip) * 2); skip = 0
            out.append(w * 2); r, c = divmod(q, 8)
            for b in range(5):
                if w >> b & 1:
                    out.append(int(c1[r, c, b]))
                    if w & 32: out.append(int(k1[r, c, b]))
        out.append(0)
    return bytes(out)


def draw(data, code, col):
    """As the C64: changes code and colours in place -> bytes used"""
    y = 0
    for sec in range(4):
        x = sec * 51
        while data[y]:
            v = data[y] >> 1; y += 1
            if v >= 64: x += v - 64; continue
            r, c = divmod(x, 8); assert c < 7 and v & 31
            for b in range(5):
                if v >> b & 1:
                    at = r * 35 + c * 5 + b; code[at] = data[y]; y += 1
                    if v & 32: col[at] = data[y]; y += 1
            x += 1
        y += 1
    return y


def link(name):
    z = np.load(BUILD / f"{name}.npz"); code, col, shapes, backs, starts = (z[k] for k in ("code", "col", "shapes", "backs", "starts")); n = len(code); snd = z["sound"]; assert len(snd) == n * 2 * SAMPLES
    rom = np.full((64, 0x4000), 255, np.uint8); items = []; assert (shapes[:, :, 0] == 255).all()
    for s, f in enumerate(starts): items.append(("set", s, backs[s].tobytes() + bytes(3) + shapes[s][:, 1:].tobytes() + code[f].tobytes() + col[f].tobytes()))
    for f in range(n):
        low, high = snd.reshape(n, 2, SAMPLES)[f]; b = bytes([0, 0, 0, int(f in starts), 0, 0, 0]) + (low | high << 4).tobytes()
        if f not in starts: b += changes(code[f - 1], col[f - 1], code[f], col[f])
        items.append(("picture", f, b))
    free = {b: list(r) for b, r in ROOM.items()}; place = {}
    for kind, k, b in sorted(items, key=lambda i: -len(i[2])):      # the biggest first, where it leaves least
        fit = [(r[1] - r[0], q) for q, r in free.items() if r[1] - r[0] >= len(b)]
        if not fit: raise SystemExit(f"the cartridge is full, {sum(len(i[2]) for i in items) / 1024:.0f} KB: take a shorter part with seconds=")
        q = min(fit)[1]; place[kind, k] = q, free[q][0]; rom[q, free[q][0]:free[q][0] + len(b)] = np.frombuffer(b, np.uint8); free[q][0] += len(b)
    for f in range(n): q, a = place["picture", f]; p, c = place["picture", (f + 1) % n]; rom[q, a:a + 3] = p, c & 255, 0x80 + (c >> 8); p, c = place["picture", (f - 1) % n]; rom[q, a + 4:a + 7] = p, c & 255, 0x80 + (c >> 8)
    for s, f in enumerate(starts): (q, a), (p, c) = place["set", s], place["picture", int(f)]; rom[q, a + 24:a + 27] = c & 255, 0x80 + (c >> 8), p          # as "rec" in src/main.s
    t = rom[0, TABLE:]; assert len(starts) <= MOST_SETS
    for s in range(len(starts)): q, a = place["set", s]; t[s], t[64 + s], t[128 + s] = q, a & 255, 0x80 + (a >> 8)
    q, a = place["picture", 0]; t[192:195] = q, a & 255, 0x80 + (a >> 8)
    main, once, video, boot = (np.fromfile(BUILD / f"{k}.bin", np.uint8) for k in ("main", "once", "video", "boot")); assert len(main) <= ONCE and len(once) <= VIDEO - ONCE and len(video) <= FILM - VIDEO and len(boot) == 0x2000
    rom[0, :len(main)] = main; rom[0, ONCE:ONCE + len(once)] = once; rom[0, VIDEO:VIDEO + len(video)] = video; rom[0, 0x2000:] = boot
    out = b"C64 CARTRIDGE   " + struct.pack(">IHHBB6x", 0x40, 0x100, 32, 1, 0) + b"BX3D FILM".ljust(32, b"\0")
    for b in range(64):
        for half in (0, 1):
            c = rom[b, half * 0x2000:half * 0x2000 + 0x2000]
            if (c != 255).any(): out += b"CHIP" + struct.pack(">IHHHH", 0x2010, 2, b, 0x8000 + half * 0x2000, 0x2000) + c.tobytes()
    (BUILD / f"{name}.crt").write_bytes(out); return rom, z, sum(r[1] - r[0] for r in free.values())


def decode(rom, n):
    """The whole film from the cartridge alone -> for each picture codes, colours, shapes, backgrounds, sound"""
    t = rom[0, TABLE:]; ram = lambda q, lo, hi: rom[q, lo + 256 * hi - 0x8000:]; r = ram(*t[192:195].astype(int)); s = -1; code = col = None
    for f in range(n):
        if r[3]:
            s += 1; b = ram(*(int(t[k + s]) for k in (0, 64, 128)))[:SET_BYTES]; back = b[:24].reshape(6, 4); shapes = np.full((6, 64, 8), 255, np.uint8); shapes[:, 1:] = b[27:-2 * ROWS * COLS].reshape(6, 63, 8); code, col = b[-2 * ROWS * COLS:].reshape(2, -1).copy()
        else: draw(r[PICTURE_BYTES:], code, col)
        yield code.copy(), col.copy(), shapes, back, np.concatenate([r[HEAD:PICTURE_BYTES] & 15, r[HEAD:PICTURE_BYTES] >> 4]); r = ram(*r[:3].astype(int))


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__); rom, z, left = link(name); st = np.searchsorted(z["starts"], range(len(z["code"])), "right") - 1
    for f, (c, k, s, b, q) in enumerate(decode(rom, len(z["code"]))):
        assert (c == z["code"][f]).all() and (k == z["col"][f]).all() and (s == z["shapes"][st[f]]).all() and (b == z["backs"][st[f]]).all() and (q == z["sound"].reshape(-1, 2 * SAMPLES)[f]).all(), f
    print(f"{name}.crt: {len(z['code'])} pictures read back equal, {len(z['starts'])} sets, {left / 1024:.0f} KB free")
