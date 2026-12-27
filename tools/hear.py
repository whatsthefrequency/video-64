"""Every sample the C64 plays, its value and its time, against the film's: hear.py name [rounds=2]   (fails if any differs; VICE logs what is written to the SID)"""
import os, subprocess, sys
import numpy as np
from layout import PERIOD, ROOT, SAMPLES, START_AT, options
CLOCK = 985248                                    # cycles in a second

(name, *_), o = options(dict(rounds=2), __doc__); q = np.load(ROOT / f"build/{name}.npz")["sound"]; want = np.tile(q, o["rounds"]); log = ROOT / f"build/{name}_sid.txt"; log.unlink(missing_ok=True)
subprocess.run([ROOT / "tools/vice.sh", ROOT / f"build/{name}_end.png", str(int(len(want) * PERIOD / 1e6) + 4)], env=dict(os.environ, CRT=str(ROOT / f"build/{name}.crt"), SOUND=f"-sound -sounddev dump -soundarg {log} -soundwarpmode 1"))
if not log.is_file(): sys.exit("VICE did not play it")
d = np.loadtxt(log, dtype=np.int64, ndmin=2); at = d[:, 0].cumsum(); on = d[:, 1] == 24; at, v = at[on], d[on, 2]; k = int((v != 0).argmax()) + SAMPLES - START_AT; at, v = at[k:], v[k:]      # the clock starts in an empty frame
n = min(len(v), len(want)); wrong = np.nonzero(v[:n] != want[:n])[0]; off = at[:n] - at[0] - np.arange(n) * PERIOD if n else np.zeros(1); off = off - np.median(off).astype(int)
print(f"{n} samples of {len(want)} ({o['rounds']} x {len(q) * PERIOD / CLOCK:.1f} s): {len(wrong)} wrong", *wrong[:5], f"; time off by {off.min()} to {off.max()} cycles, 99% within {np.percentile(np.abs(off), 99):.0f} of {PERIOD}")
sys.exit(bool(n < len(want) or len(wrong) or np.abs(off).max() >= PERIOD))
