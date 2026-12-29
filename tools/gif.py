"""Records pictures of a cartridge as an animation, from VICE: gif.py name first last docs/out.gif"""
import subprocess, sys
import numpy as np
from layout import ABOVE, BUILD, COLS, FPS, options
from live import check, folder

(name, a, b, out), _ = options({}, __doc__); a, b = int(a), int(b); d = folder(f"gif_{a}"); bad = check(name, dict(np.load(BUILD / f"{name}.npz")), a, b, b - a, d)[0]
if bad: sys.exit(f"wrong: {bad[:3]}")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-start_number", str(a), "-i", d / "%03d.png", "-vf", f"crop={COLS * 8}:200:52:{ABOVE},scale=iw*2:ih*2:flags=neighbor,split[a][b];[a]palettegen=max_colors=16[p];[b][p]paletteuse=dither=none", out], check=True)
