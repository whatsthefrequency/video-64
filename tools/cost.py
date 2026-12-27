"""What each part of a picture costs on the C64, against what the encoder thinks: cost.py name first last"""
import numpy as np
from clock import labels, start
from film import groups
from layout import ROOT, options

(name, a, b), _ = options({}, __doc__); a, b = int(a), int(b); z = np.load(ROOT / f"build/{name}.npz"); model = np.r_[0, groups(z["code"], z["col"])[1]]; L = labels(); p, m = start(name); steps = ("drawn", "work", "done"); where = {L[k]: k for k in ("now", *steps)}; rows = []
def stop(): q = m.regs(); return where.get(int(q[0][2:], 16)), int(q[-1])
try:
    m.cmd(f"break exec ${L['now']:04x}"); m.cmd(f"ignore 1 {a:x}"); m.go(); [m.cmd(f"break exec ${L[k]:04x}") for k in steps]; now = stop()[1]
    for f in range(a, b):
        at = {}
        while "now" not in at: m.go(); k, t = stop(); at.setdefault(k, t)
        rows.append((f, f in z["starts"], model[f], at["drawn"] - now, at["work"] - at["drawn"], at["done"] - at["work"], at["now"] - now)); now = at["now"]
finally: p.kill(); p.wait()
rows = np.array(rows, float); new = rows[:, 1] == 1; print("picture, new set, model | real cycles: drawing, sound, preparing, whole"); print(rows[:18].astype(int)); k = np.polyfit(rows[~new, 2], rows[~new, 3], 1); print(f"drawing = {k[0]:.3f} x model + {k[1]:.0f}; sound {rows[:, 4].mean():.0f}")
if new.any(): print(f"showing a set {rows[new, 3].mean():.0f}; preparing a set {[int(rows[(rows[:, 0] >= s) & (rows[:, 0] < e), 5].sum()) for s, e in zip(z['starts'], z['starts'][1:]) if a <= s and e <= b]}")
