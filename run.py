#!/usr/bin/env python3
"""python3 run.py --harness treeaudit --task tasks/kiln --budget 5 [--target 6000] [--model haiku]

Budget is in dollars with the claude backend, and in whatever unit the dispatcher reports with --queue.
"""
import argparse, importlib, json, time, traceback
from pathlib import Path
import core

HARNESSES = ["tree2", "treeaudit", "playbook", "playbook_audit"]

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--harness", required=True, choices=HARNESSES)
    a.add_argument("--task", required=True)
    a.add_argument("--budget", type=float, required=True)
    a.add_argument("--max-calls", type=int, default=40)
    a.add_argument("--target", type=float, help="stop once the best score is at least this good")
    a.add_argument("--model")
    a.add_argument("--queue", help="directory for an outside dispatcher, instead of the claude command")
    a.add_argument("--start", help="directory with a solution to start from (a saved, stuck run)")
    a.add_argument("--start-notes", help="file with the report that came with that solution")
    a.add_argument("--out")
    o = a.parse_args()
    task = core.Task(o.task)
    out = o.out or f"runs/{task.name}/{o.harness}-{time.strftime('%m%d-%H%M%S')}"
    R = core.Run(task, core.queue(o.queue) if o.queue else core.claude_cli(o.model), out,
                 o.budget, o.max_calls, o.target, o.start,
                 Path(o.start_notes).read_text() if o.start_notes else "")
    try:
        importlib.import_module(f"harnesses.{o.harness}").run(R)
        why = "finished"
    except core.Stop as e:
        why = str(e)
    except Exception as e:
        traceback.print_exc()
        why = f"error: {e}"
    R.log(kind="end", why=why)
    reached = {str(t): next((dict(cost=e["cost"], calls=e["calls"], t=e["t"]) for e in R.events
                             if e["best"] is not None and not task.better(t, e["best"])), None) for t in task.targets}
    s = dict(harness=o.harness, task=task.name, start=R.start, best=R.best, cost=round(R.cost, 4), calls=R.calls,
             seconds=round(time.time() - R.t0), stopped=why, reached=reached)
    (Path(out) / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))
