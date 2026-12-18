"""A run that is killed twice and resumed must end exactly like one that was never interrupted."""
import hashlib, importlib, json, random, shutil, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core
TOY = Path(__file__).parent / "toy"
class Killed(Exception): pass
def mock(seed, die_at=()):
    def f(prompt, cwd, rec, left):
        n = int(rec.name[:3]); r = int(hashlib.md5(f"{seed}{n}".encode()).hexdigest(), 16) % 1000 / 1000
        time.sleep(0.01 + 0.04 * r)
        if n in die_at: raise Killed
        if "You supervise a team" in prompt:
            return ("no json" if r < .3 else '```json\n{"reflection":"r","roles":[{"name":"a","prompt":"p"},{"name":"b","prompt":"q"}],"phases":[["a"],["b"]]}\n```'), 1 + r
        x = cwd / "x.txt"; v = x.read_text() or "b"
        if r < .6: x.write_text(str(round(float(v) * .9, 3)) if v[0] != "b" else "90")
        elif r < .7: x.write_text("bad")
        for name in ("PLAYBOOK.md", "LEARNINGS.md"):
            p = cwd / name
            if p.exists(): p.write_text(p.read_text() + f" n{n}")
        return f"done\nSUMMARY: s{n}", 1 + r
    return f
def go(h, seed, out, die_at=()):
    R = core.Run(core.Task(TOY), mock(seed, die_at), out, 40, 60, None, TOY / "files", "notes")
    try: importlib.import_module("harnesses." + h).run(R)
    except core.Stop: pass
    except Killed: return None
    res = {p.parent.name: json.loads(p.read_text()) for p in sorted(Path(out).glob("calls/*/result.json"))}
    import re
    prompts = [re.sub(r"/ws_\d+/", "/ws/", p.read_text()).replace(str(Path(out).resolve()), "OUT") for p in sorted(Path(out).glob("calls/*/prompt.md"))]
    return R.best, round(R.cost, 6), R.calls, [(k, v["score"], v["cost"]) for k, v in res.items()], prompts
bad = 0
for h in ["tree2", "treeaudit", "playbook", "playbook_audit"]:
    for seed in range(5):
        d = tempfile.mkdtemp()
        whole = go(h, seed, d + "/a")
        assert go(h, seed, d + "/b", (7,)) is None and go(h, seed, d + "/b", (14, 15)) is None
        same = go(h, seed, d + "/b") == whole; bad += not same
        print(f"{h:12} seed {seed}: best {whole[0]} calls {whole[2]} same after two kills: {same}")
        shutil.rmtree(d)
sys.exit(bad)
