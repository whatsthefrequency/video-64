"""Where on the screen things happen: clock.py name label[+offset] ... [times=12]   -> line and cycle of each time the C64 gets there"""
import collections, os, re, socket, subprocess
from layout import ROOT, options
from monitor import Monitor


def labels(): return {n: int(a, 16) for a, n in re.findall(r"^al (\w+) \.(\w+)$", (ROOT / "build/main.lbl").read_text(), re.M)}


def start(name):
    """build/<name>.crt in an emulator of its own, waiting for commands"""
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    p = subprocess.Popen([ROOT / "tools/vice.sh", ROOT / f"build/clock{port}.png", "400", "-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{port}"], env=dict(os.environ, CRT=str(ROOT / f"build/{name}.crt")))
    try: return p, Monitor(port)
    except BaseException: p.kill(); p.wait(); raise


if __name__ == "__main__":
    (name, *places), o = options(dict(times=12), __doc__); L = labels()
    for q in places:
        at, _, plus = q.partition("+"); a = (L[at] if at in L else int(at, 16)) + int(plus or 0)
        for attempt in range(4):                  # now and then VICE misses its first command
            p, m = start(name)
            try:
                m.cmd(f"break exec ${a:04x}"); seen = collections.Counter()
                for _ in range(o["times"]): m.go(); seen[tuple(m.regs()[-3:-1])] += 1
                print(q, hex(a), dict(seen)); break
            except TimeoutError: pass
            finally: p.kill(); p.wait()
