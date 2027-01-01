"""Colours, light and dots: what a block of 8 x 8 thin pixels can look like on the C64"""
import itertools
from concurrent.futures import ThreadPoolExecutor
import numpy as np, torch
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from c64color import PALETTE_RGB, linear_to_oklab, srgb_to_linear
DEV = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
T = lambda x: torch.tensor(np.asarray(x), device=DEV)
LIN = srgb_to_linear(PALETTE_RGB); LUM = linear_to_oklab(LIN)[:, 0]

# every two colours, the darker one first, and what 0-24 parts of the lighter one between them look like
PAIRS = np.array([sorted(s, key=lambda c: LUM[c]) for s in itertools.combinations_with_replacement(range(16), 2)]); part = np.arange(25) / 24
A, B = LIN[PAIRS[:, 0]][:, None], LIN[PAIRS[:, 1]][:, None]; STEP = linear_to_oklab(A * (1 - part)[None, :, None] + B * part[None, :, None]).astype(np.float32)
GRAIN = (((linear_to_oklab(A) - linear_to_oklab(B)) ** 2).sum(-1) * (4 * part * (1 - part)) ** .5).astype(np.float32)      # how much the dots are seen. The root: a few lonely ones are seen more than many
SKIN = linear_to_oklab(LIN[[0, 9, 8, 10, 1]])


BRIGHT = np.clip(srgb_to_linear(np.arange(256)) * 1.25, 0, 1) ** .9


def grade(rgb, sat=1.25):
    x = BRIGHT[rgb]; g = x @ np.array([.2126, .7152, .0722]); return np.clip(g[..., None] + (x - g[..., None]) * sat, 0, 1)


def skin(lab, m):
    """How much each pixel of the faces is skin: by its hue, and not grey"""
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])); size = np.hypot(lab[..., 1], lab[..., 2]); return m * np.clip((size - .015) / .03, 0, 1) * np.clip((75 - np.abs(hue - 40)) / 25, 0, 1)


def light(rgb, m, o, face):
    """The picture in OkLab, sharpened in light only. In faces (m, 0-1) shadows are lifted, towards the lightness "face", and eyes and mouths made stronger: the C64 has few colours that suit a face"""
    lab = linear_to_oklab(grade(rgb)); L = lab[..., 0]
    if m.max() > .01:
        base = gaussian_filter(L, 9); new = np.clip(face + o["flat"] * (base - face) + o["detail"] * (L - base), 0, 1); new = L + m * (new - L); lab[..., 1:] *= np.clip((new + .05) / (L + .05), .5, 1.6)[..., None]; lab[..., 0] = new
        s = o["skin"] * skin(lab, m)
        for k in (1, 2): lab[..., k] += s * (np.interp(new, SKIN[:, 0], SKIN[:, k]) - lab[..., k])       # one scale for skin, black - brown - orange - light red - white, or every block picks another
    L = lab[..., 0]; d = L - gaussian_filter(L, o["radius"]); lab[..., 0] = np.clip(L + o["sharp"] * np.clip(d, -.12, .12), 0, 1); return lab.astype(np.float32)


def steady(face, cut):
    """Faces that do not come and go from one picture to the next, within each shot"""
    return np.concatenate([gaussian_filter1d(face[a:b], 4, axis=0, mode="nearest") for a, b in zip(cut[:-1], cut[1:])])


def own(rgb, m):
    """How light the lit side of the skin in this picture is, or nan. The lit side: a light face in shadow is not a dark one"""
    lab = linear_to_oklab(grade(rgb[::2, ::2])); s = skin(lab, np.clip(m[::2, ::2] * 4 - 3, 0, 1) ** 2).ravel()          # only the middle of the face: the wall beside it can have the colour of skin
    if s.sum() < 15: return np.nan
    L = gaussian_filter(lab[..., 0], 2).ravel(); k = np.argsort(L); return L[k][np.searchsorted(s[k].cumsum(), .8 * s.sum())]


def lightness(found, cut, most):
    """For each picture what its faces are lifted towards: at most this, and never lighter than they are themselves. Even within each shot"""
    out = np.full(len(found), float(most))
    for a, b in zip(cut[:-1], cut[1:]):
        x = found[a:b]; there = np.isfinite(x)
        if there.any():
            even = lambda q: gaussian_filter1d(q, 12, mode="nearest", truncate=50); near = even(there.astype(float)); at = np.flatnonzero(there)
            out[a:b] = np.minimum(most, np.where(near > 1e-9, even(np.where(there, x, 0.)) / np.maximum(near, 1e-9), np.interp(np.arange(b - a), at, x[at])))          # far from all of them: the nearest one
    return out


def mask(face): return gaussian_filter(np.clip(face * 1.6, 0, 1).repeat(8, 0).repeat(8, 1), 7) if face.any() else np.zeros((200, 320), np.float32)      # with soft edges


def dizzy(levels, seed=1):
    """Each shape gets dots of its own (Liam Appelbe's dizzy dithering): the pixels in random order, the error goes to neighbours that wait, also round the edges"""
    rng = np.random.default_rng(seed); n = len(levels); v = (levels / 24.).astype(float).reshape(n, 8, 8).copy(); todo = np.ones((n, 8, 8), bool); out = np.zeros((n, 8, 8), int); order = np.argsort(rng.random((n, 64)), 1); i = np.arange(n)
    N = [(0, 1, 1.), (0, -1, 1.), (1, 0, 1.), (-1, 0, 1.), (1, 1, .1), (1, -1, .1), (-1, 1, .1), (-1, -1, .1)]
    for s in range(64):
        y, x = order[:, s] // 8, order[:, s] % 8; q = (v[i, y, x] > .5).astype(int); out[i, y, x] = q; todo[i, y, x] = False; e = v[i, y, x] - q
        w = np.stack([g * todo[i, (y + a) % 8, (x + b) % 8] for a, b, g in N]); t = w.sum(0); w = w / np.where(t > 0, t, 1)
        for (a, b, _), g in zip(N, w): v[i, (y + a) % 8, (x + b) % 8] += e * g
    return out.reshape(n, 64)


# what the eye gets of a block of 8 x 8: its dots run together a little, and it must be right as a whole, or it is seen as a square. RAW: how much each dot counts by itself, WHOLE: the mean of the block
RAW, WHOLE = .12, 30; _k = np.array([[max(0, 2 - abs(a - b)) for b in range(8)] for a in range(8)], np.float32); BLUR = T(_k / _k.sum(1, keepdims=True)); PAINT = T(LIN.astype(np.float32))
_e = np.eye(3); LMS = linear_to_oklab(_e, 1.) @ np.linalg.inv([[.2104542553, 1.9779984951, .0259040371], [.7936177850, -2.4285922050, .7827717662], [-.0040720468, .4505937099, -.8086757660]])          # cube roots of the first step
TO_LMS = T((LMS ** 3).astype(np.float32)); TO_LAB = T((np.array([[.2104542553, 1.9779984951, .0259040371], [.7936177850, -2.4285922050, .7827717662], [-.0040720468, .4505937099, -.8086757660]]) * [1, 1.5, 1.5]).astype(np.float32)); FROM_LMS, FROM_LAB = (T(np.linalg.inv(m.cpu().numpy())) for m in (TO_LMS, TO_LAB))


def lab(z): return (z.clamp(min=0) @ TO_LMS).clamp(min=1e-9) ** (1 / 3) @ TO_LAB
def linear(z): return ((z @ FROM_LAB).clamp(min=0) ** 3 @ FROM_LMS).clamp(0, 1)


def seen(z):
    """[..., 64, 3] in linear light -> numbers whose squared differences are how different two blocks look"""
    q = z.reshape(*z.shape[:-2], 8, 8, 3); soft = torch.einsum("ab,...bcd,ec->...aed", BLUR, q, BLUR); return torch.cat([lab(soft).flatten(-3), lab(q).flatten(-3) * RAW ** .5, lab(z.mean(-2)) * WHOLE ** .5], -1)


def difference(pairs):
    """[(picture, film)] -> how far apart they are when seen close by, normally and from afar"""
    seen = lambda lin, s: linear_to_oklab(np.clip(gaussian_filter(lin, (s, s, 0)), 0, 1))
    def one(p): a, b = srgb_to_linear(p[0]), grade(p[1]); return [((seen(a, s) - seen(b, s)) ** 2).sum(-1).mean() ** .5 * 100 for s in (1, 2, 3)]
    with ThreadPoolExecutor(8) as ex: return np.mean(list(ex.map(one, pairs)), 0)
