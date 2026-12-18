"""Shared runner. A harness is a function run(R); everything task-specific lives in tasks/<name>/.

tasks/<name>/task.json   goal text, editable files, direction, score targets
tasks/<name>/files/      starting state, copied into every workspace
tasks/<name>/eval.sh     run inside a clean copy of files/ + the candidate's editable files;
                         prints "SCORE: <number>" only if the candidate is valid; $TASK_DIR holds hidden data
"""
import json, os, re, shutil, subprocess, tempfile, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Stop(Exception):
    pass


class Task:
    def __init__(self, path):
        self.dir = Path(path).resolve()
        cfg = json.loads((self.dir / "task.json").read_text())
        self.name, self.goal = self.dir.name, cfg["goal"]
        self.editable, self.lower = cfg["editable"], cfg["direction"] == "lower"
        self.targets, self.timeout = cfg.get("targets", []), cfg.get("eval_timeout", 120)

    def score(self, src):
        """Score the editable files found in src, in a fresh copy of the task. Returns (score|None, log)."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t) / "w"
            shutil.copytree(self.dir / "files", t)
            for f in self.editable:
                if not (Path(src) / f).is_file():
                    return None, f"missing {f}"
                shutil.copy(Path(src) / f, t / f)
            shutil.copy(self.dir / "eval.sh", t / "eval.sh")
            try:
                p = subprocess.run(["bash", "eval.sh"], cwd=t, capture_output=True, text=True, timeout=self.timeout,
                                   env={**os.environ, "TASK_DIR": str(self.dir)})
            except subprocess.TimeoutExpired:
                return None, "eval timed out"
        out = p.stdout + p.stderr
        m = re.findall(r"^SCORE: (-?[\d.]+)$", p.stdout, re.M)
        return (float(m[-1]) if m and p.returncode == 0 else None), out[-2000:]

    def better(self, a, b):
        if a is None or b is None:
            return a is not None
        return a < b if self.lower else a > b

    def rules(self):
        return (f"{self.goal}\n\nOnly these files count: {', '.join(self.editable)}. "
                f"Score: {'lower' if self.lower else 'higher'} is better. Run `./score` in your working directory "
                "for the official score. Work only inside your working directory; do not use the web, do not look "
                "for solutions elsewhere on this machine, and do not exploit bugs in the scorer.")


@dataclass
class Call:
    role: str
    prompt: str
    ws: Path = None      # workspace to work in and be scored on; None = a thinking-only call
    tag: str = ""


class Run:
    def __init__(self, task, backend, out, budget, max_calls=40, target=None, start=None, notes=""):
        self.task, self.backend, self.out = task, backend, Path(out).resolve()
        self.budget, self.max_calls, self.target = budget, max_calls, target
        self.cost, self.calls, self.lock, self.t0 = 0.0, 0, threading.Lock(), time.time()
        self.resumed = len(list(self.out.glob("calls/*/result.json"))) if self.out.exists() else 0
        self.out.mkdir(parents=True, exist_ok=True)
        self.attempt = len(list(self.out.glob("ws_*"))) + 1   # every process gets its own folder of workspaces
        (self.out / f"ws_{self.attempt}").mkdir()
        self.n_ws = 0
        self.events = []
        self.best_dir = self.out / "best"
        shutil.rmtree(self.best_dir, ignore_errors=True)
        shutil.copytree(task.dir / "files", self.best_dir)
        self.notes = notes          # what the agent that wrote the starting solution reported, if it is not the baseline
        if start:
            self.put(start, self.best_dir)
        self.start, _ = task.score(self.best_dir)
        self.best = self.start
        self.start_dir = self.out / "start"
        self.put(self.best_dir, self.start_dir)
        self.log(kind="resume" if self.resumed else "start", score=self.start)

    # ---- records
    def log(self, **e):
        e = dict(t=round(time.time() - self.t0, 1), cost=round(self.cost, 4), calls=self.calls, best=self.best, **e)
        self.events.append(e)
        with open(self.out / "events.jsonl", "a") as f:
            f.write(json.dumps(e) + "\n")

    def left(self):
        return self.budget - self.cost

    # ---- workspaces
    def workspace(self, src=None, name=None):
        """New working directory holding the task, with the editable files taken from src."""
        self.n_ws += 1
        ws = self.out / f"ws_{self.attempt}" / (name or f"w{self.n_ws:03d}")
        shutil.copytree(self.task.dir / "files", ws)
        self.put(src or self.task.dir / "files", ws)
        s = ws / "score"
        s.write_text(f"#!/bin/bash\nexec python3 '{ROOT}/score_cli.py' '{self.task.dir}' \"$(cd \"$(dirname \"$0\")\" && pwd)\"\n")
        s.chmod(0o755)
        return ws

    def put(self, src, dst):
        Path(dst).mkdir(parents=True, exist_ok=True)
        for f in self.task.editable:
            if (Path(src) / f).is_file():   # an agent may have deleted it: then the score is None
                shutil.copy(Path(src) / f, Path(dst) / f)

    def submit(self, ws, by):
        score, log = self.task.score(ws)
        with self.lock:
            if self.task.better(score, self.best):
                self.best = score
                self.put(ws, self.best_dir)
            self.log(kind="score", by=by, score=score)
        return score, log

    # ---- agents
    def agents(self, calls):
        """Run calls in parallel. Returns [(reply, score|None, cost)]. Raises Stop when the run is over."""
        if self.left() <= 0 or self.calls >= self.max_calls:
            raise Stop("budget")
        calls = calls[: self.max_calls - self.calls]
        todo = []
        for c in calls:
            self.calls += 1
            d = self.out / "calls" / f"{self.calls:03d}_{re.sub(r'[^A-Za-z0-9]+', '_', c.role)[:30]}"
            todo.append((self.calls, c, d))
        # A resumed run replays its finished calls from disk, in the order in which they finished.
        done = {n: json.loads((d / "result.json").read_text()) for n, c, d in todo if (d / "result.json").exists()}
        for n, c, d in sorted((x for x in todo if x[0] in done), key=lambda x: done[x[0]]["finished"]):
            self.cost += done[n]["cost"]
            if c.ws:
                subprocess.run(["cp", "-a", f"{d}/after/.", str(c.ws)], check=True)
                if self.task.better(done[n]["score"], self.best):
                    self.best = done[n]["score"]
                    self.put(d / "after", self.best_dir)
        fresh = [x for x in todo if x[0] not in done]
        if fresh:
            with ThreadPoolExecutor(len(fresh)) as ex:
                for x, res in zip(fresh, ex.map(lambda x: self._one(*x), fresh)):
                    done[x[0]] = res
        if self.target is not None and not self.task.better(self.target, self.best):
            raise Stop("target reached")
        return [(done[n]["text"], done[n]["score"], done[n]["cost"]) for n, _, _ in todo]

    def _one(self, n, c, d):
        d.mkdir(parents=True, exist_ok=True)
        (d / "reply.md").unlink(missing_ok=True)  # left over from an interrupted attempt
        prompt = c.prompt
        if c.ws:
            prompt = f"# Task\n{self.task.rules()}\n\nYour working directory: {c.ws}\n\n# Your role\n{c.prompt}"
        (d / "prompt.md").write_text(prompt)
        text, cost = self.backend(prompt, c.ws or d, d, self.left())
        (d / "reply.md").write_text(text)
        with self.lock:
            self.cost += cost
            self.log(kind="call", n=n, role=c.role, call_cost=cost)
        score = None
        if c.ws:
            sub = d / "submitted"         # score a copy, so that a teammate cannot change it meanwhile
            self.put(c.ws, sub)
            score = self.submit(sub, f"{n}:{c.role}")[0]
            shutil.rmtree(d / "after", ignore_errors=True)
            subprocess.run(["cp", "-a", str(c.ws), str(d / "after")])
            self.put(sub, d / "after")
        res = dict(text=text, score=score, cost=cost, finished=time.time())
        (d / "result.tmp").write_text(json.dumps(res))
        (d / "result.tmp").rename(d / "result.json")
        return res

    def ask_json(self, role, prompt):
        """Thinking-only call that must answer with a fenced json block. Up to five retries, as in EAT."""
        for _ in range(6):
            text = self.agents([Call(role, prompt)])[0][0]
            try:
                return json.loads(re.findall(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)[-1])
            except (IndexError, ValueError):
                prompt += "\n\nYour last answer had no valid ```json block. Answer again, ending with one."
        raise ValueError(f"{role} gave no JSON")


# ---- backends: f(prompt, cwd, record_dir, money_left) -> (reply, cost)
def claude_cli(model=None):
    def f(prompt, cwd, rec, left):
        cmd = ["claude", "-p", "--output-format", "json", "--no-session-persistence",
               "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep", "--disallowedTools", "WebSearch,WebFetch,Agent",
               "--max-budget-usd", f"{max(left, 0.05):.2f}"] + (["--model", model] if model else [])
        p = subprocess.run(cmd, input=prompt, cwd=cwd, capture_output=True, text=True)
        (rec / "raw.json").write_text(p.stdout + p.stderr)
        try:
            d = json.loads(p.stdout)
        except ValueError:
            raise RuntimeError(f"claude failed: {(p.stdout + p.stderr)[:500]}")
        if d.get("api_error_status") or (d.get("is_error") and not d.get("total_cost_usd")):
            raise RuntimeError(f"claude failed: {d.get('result')}")
        return d.get("result") or "", d.get("total_cost_usd", 0.0)
    return f


def queue(qdir):
    """Hand calls to an outside dispatcher: write <id>.json, wait for <id>.done holding {"cost": x}."""
    q = Path(qdir).resolve()
    q.mkdir(parents=True, exist_ok=True)

    def f(prompt, cwd, rec, left):
        for old in q.glob("*.json"):   # a request left by an interrupted attempt
            if not old.with_suffix(".done").exists() and json.loads(old.read_text())["reply"] == str(rec / "reply.md"):
                old.rename(old.with_suffix(".stale"))
        i = uuid.uuid4().hex[:6]
        tmp = q / f"{i}.tmp"
        tmp.write_text(json.dumps(dict(id=i, prompt=str(rec / "prompt.md"), cwd=str(cwd), reply=str(rec / "reply.md"))))
        tmp.rename(q / f"{i}.json")
        while not (q / f"{i}.done").exists():
            time.sleep(1)
        r = rec / "reply.md"
        return (r.read_text() if r.exists() else ""), float(json.loads((q / f"{i}.done").read_text())["cost"])
    return f
