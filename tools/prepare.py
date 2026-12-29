"""A film file -> 25 pictures a second (30 for NTSC) of 280 x 200, where the shots begin, where the faces are, and the sound in 4 bits"""
import subprocess
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
import numpy as np
from scipy.ndimage import uniform_filter1d
from layout import COLS, FPS, HEARD, LEFT, LINES, NTSC, SAMPLES, SECONDS
W, H, RATE = COLS * 8, 200, round(FPS * 2 * LINES) if NTSC else SAMPLES * 50; WIDE = "gt(dar,1.4)"


def run(*cmd):
    try: r = subprocess.run([str(c) for c in cmd], capture_output=True)
    except FileNotFoundError: raise SystemExit(f"{cmd[0]} is not installed")
    if r.returncode: raise SystemExit(f"{cmd[0]}: " + "\n".join(r.stderr.decode(errors="replace").splitlines()[:3]))
    return r.stdout


def probe(path, what, stream=None):
    """The first value ffprobe has for this, or "" """
    out = run("ffprobe", "-v", "error", *(["-select_streams", stream] if stream else []), "-show_entries", what, "-of", "default=nw=1:nk=1", path).decode().split(); return out[0] if out else ""


def part(path, start, seconds):
    """How many seconds to take"""
    try: left = float(probe(path, "format=duration")) - start
    except ValueError: left = seconds or SECONDS
    if left <= 0: raise SystemExit("start= is after the end of the film")
    want = min(seconds or left, left)
    if want > SECONDS: print(f"a cartridge holds {SECONDS} seconds: taking that much from {start:g} s on. Choose with start= and seconds=", flush=True)
    return min(want, SECONDS)


def pictures(path, start, seconds, crop, fit):
    """crop: w:h:x:y in the film's own pixels. Else the middle in 4:3, or with fit all of it. What is not 4:3 then gets black sides, in whole characters"""
    if not probe(path, "stream=index", "v:0"): raise SystemExit(f"no pictures in {path}")
    fps = next((r for r in (probe(path, f"stream={k}", "v:0") for k in ("avg_frame_rate", "r_frame_rate")) if r and not r.startswith("0/") and not r.endswith("/0")), "25"); fps = min(Fraction(fps), 60); rate = float(fps)
    middle = f"crop={crop}," if crop else "" if fit else "crop=w='min(iw,round(ih*4/3/sar))':h='min(ih,round(iw*sar*3/4))',"
    size = f"scale=w='if({WIDE},{W},if(lt(dar,1.27),max(8,round(dar*{W * .75}/8)*8),{W}))':h='if({WIDE},max(8,round({H * 4 / 3}/dar/8)*8),{H})':flags=area"
    raw = run("ffmpeg", "-v", "error", "-ss", start, "-t", seconds, "-i", path, "-map", "0:v:0", "-vf", f"fps={fps}:start_time=0,{middle}{size},pad={W}:{H}:'trunc((ow-iw)/16)*8':'trunc((oh-ih)/16)*8'", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    v = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3); g = v[:, ::3, ::3].astype(np.float32).mean(-1); n = round(len(v) / rate * FPS); best = None
    if n < 25: raise SystemExit("that is less than a second of film")
    for ph in np.arange(0, 1, .05):                # when in each picture's time to look: where the fewest pictures come twice
        i = np.minimum(((np.arange(n) + ph) / FPS * rate).astype(int), len(v) - 1); d = np.abs(np.diff(g[i], axis=0)).mean((1, 2)); mid = np.array([np.median(d[max(0, k - 5):k + 6]) for k in range(len(d))])
        score = ((d < .35 * mid) | (d > 1.8 * mid) & (mid > 1)).sum()
        if best is None or score < best[0]: best = score, i
    out = np.zeros((n, H, 320, 3), np.uint8); out[:, :, LEFT:LEFT + W] = v[best[1]]; return out


def shots(v, least=10):
    """The first picture of each shot: there all colours change at once. With a mosaic or a fast pan only the shapes do. Two in a row is a cut with a blended picture"""
    p = v[:, ::4, LEFT:LEFT + W:4]; g = p[:, :48].astype(np.float32).reshape(len(v), 6, 8, 7, 10, 3).mean((2, 4)); far = np.abs(np.diff(g, axis=0)).mean((1, 2, 3)); q = (p // 64).astype(int) @ np.array([16, 4, 1])
    h = np.stack([np.bincount(x.ravel(), minlength=64) for x in q]) / q[0].size; tone = np.abs(np.diff(h, axis=0)).sum(1) / 2; out = [0]
    def jump(d, k): return d[k] / max(1e-6, np.percentile(np.r_[d[max(0, k - 6):max(0, k - 1)], d[k + 2:k + 7], 0], 80))
    hit = [k for k in range(len(tone)) if tone[k] > .2 and jump(tone, k) > 3 or far[k] > 15 and jump(far, k) > 4]
    for k in hit:
        if k + 1 in hit: continue
        if k + 1 - out[-1] >= least and len(v) - k - 1 >= least: out.append(k + 1)
    return out + [len(v)]


def find(im):
    import cv2; cv2.setNumThreads(1); c = [cv2.CascadeClassifier(cv2.data.haarcascades + f"haarcascade_{n}.xml") for n in ("frontalface_alt2", "profileface")]
    g = cv2.resize(cv2.equalizeHist(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)), (640, 400)); got = []
    for d in c: got += [tuple(r) for r in d.detectMultiScale(g, 1.08, 5, minSize=(44, 44))]
    got += [(640 - x - w, y, w, h) for x, y, w, h in c[1].detectMultiScale(g[:, ::-1], 1.08, 5, minSize=(44, 44))]; m = np.zeros((25, 40), np.float32)
    for x, y, w, h in got: m[max(0, y // 16):(y + h) // 16 + 1, max(0, x // 16):(x + w) // 16 + 1] = 1
    return m


def faces(v):
    """[pictures, 25, 40] from 0 to 1. A face stays a while: a single hit is a mistake"""
    with ProcessPoolExecutor(8) as ex: m = np.stack(list(ex.map(find, v, chunksize=25)))
    near = uniform_filter1d(m, 13, axis=0, mode="constant"); return np.clip((near - .15) * 3, 0, 1).astype(np.float32)


def sound(path, start, n):
    """Samples of 0-15 for n pictures, the loud parts pressed down so that the quiet ones are heard"""
    silent = np.full(n * 2 * SAMPLES, 8, np.uint8)
    if not probe(path, "stream=index", "a:0"): return silent
    raw = run("ffmpeg", "-v", "error", "-ss", start, "-t", n / FPS, "-i", path, "-map", "0:a:0", "-af", "aresample=async=1:first_pts=0,highpass=f=120,acompressor=threshold=-20dB:ratio=3:makeup=6dB,lowpass=f=3700,alimiter=limit=0.95", "-ac", "1", "-ar", RATE, "-f", "f32le", "-")
    x = np.frombuffer(raw, np.float32)
    if NTSC: x = np.pad(x, (0, max(0, n * 2 * LINES - len(x)))); x = x[(np.arange(n * 2)[:, None] * LINES + np.arange(SAMPLES) * 2).ravel().clip(max=len(x) - 1)]      # a value for each line: take those where a sample is played
    x = x[:len(silent)]
    if len(x) and np.abs(x).max() > 1e-4: silent[:len(x)] = np.clip(np.round((x / np.abs(x).max() * .5 + .5) * 15), 0, 15)
    return silent
