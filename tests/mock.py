"""Runs every harness with a fake agent on a trivial task: exercises plateaus, bad JSON, invalid scores, stops."""
import importlib, json, random, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import core
def mock(rng):
    def f(prompt, cwd, rec, left):
        if "You supervise a team" in prompt:
            if rng.random() < .3: return "no json", 1
            return '```json\n{"reflection":"r","roles":[{"name":"a","prompt":"p"},{"name":"b","prompt":"q"}],"phases":[["a","b"]]}\n```', 1
        if "genuinely different strategies" in prompt:
            return '```json\n' + json.dumps({"strategies":[{"name":f"s{i}","plan":"p {x}"} for i in range(3)]}) + '\n```', 1
        if "You improve the SEARCH PROCEDURE" in prompt:
            return ("```python\nbroken(\n```" if rng.random() < .5 else "```python\nimport json,sys\ns=json.load(sys.stdin)\nprint(json.dumps([{'start_from':'best','prompt':'x'},{'start_from':'scratch','prompt':'y'}]))\n```"), 1
        x = cwd / "x.txt"; r = rng.random()
        if r < .4: v = x.read_text() or "b"; x.write_text(str(int(float(v) * .8)) if v[0] != "b" else "90")
        elif r < .5: x.write_text("bad")
        return "done\nSUMMARY: s\nNOTES: n", 1
    return f
for h in ["tree2", "treeaudit", "playbook", "playbook_audit"]:
    for seed in range(6):
        d = tempfile.mkdtemp(); rng = random.Random(seed)
        R = core.Run(core.Task(Path(__file__).parent / "toy"), mock(rng), d + "/r", 40, 60, 10 if seed < 3 else None,
                     *((Path(__file__).parent / "toy" / "files", "notes") if seed % 2 else ()))
        try: importlib.import_module("harnesses." + h).run(R); why = "returned"
        except core.Stop as e: why = str(e)
        print(f"{h:10} seed {seed}: {R.start} -> {R.best} calls={R.calls} stop={why}")
        shutil.rmtree(d)
