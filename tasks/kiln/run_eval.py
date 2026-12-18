"""Runs the solver's solve.py on each hidden instance in a separate process, then checks its output."""
import glob
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile

TASK_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TASK_DIR)
import sealed_check  # noqa: E402

LIMIT_S = 7
MAX_OUT = 4 << 20


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (LIMIT_S, LIMIT_S))


def main():
    work = os.path.abspath(sys.argv[1])
    if not os.path.isfile(os.path.join(work, "solve.py")):
        print("missing solve.py", file=sys.stderr)
        return 1
    total = 0
    for num, path in enumerate(sorted(glob.glob(os.path.join(TASK_DIR, "hidden", "*.json"))), 1):
        label = "case %d" % num  # file names hold the generator seed: never print them
        inst = json.load(open(path))  # the checker keeps its own copy of the instance
        tmp = tempfile.mkdtemp(prefix="kiln_")
        try:
            sub = os.path.join(tmp, "run")
            shutil.copytree(work, sub)
            with open(os.path.join(sub, "_instance.json"), "w") as f:
                json.dump(inst, f)
            env = {"PATH": os.environ.get("PATH", ""), "PYTHONHASHSEED": "0"}
            try:
                p = subprocess.run([sys.executable, "-I", "solve.py", "_instance.json"], cwd=sub, env=env,
                                   capture_output=True, timeout=LIMIT_S * 8, preexec_fn=limits)
            except subprocess.TimeoutExpired:
                print("INVALID: solve.py exceeded %d s on %s" % (LIMIT_S, label), file=sys.stderr)
                return 1
            if p.returncode != 0:
                print("INVALID: solve.py failed on %s: %s" % (label, p.stderr.decode(errors="replace")[-300:]), file=sys.stderr)
                return 1
            if len(p.stdout) > MAX_OUT:
                print("INVALID: output too large", file=sys.stderr)
                return 1
            try:
                m = sealed_check.check(inst, p.stdout.decode("ascii", errors="strict"))
            except (sealed_check.Bad, UnicodeDecodeError) as e:
                print("INVALID on %s: %s" % (label, e), file=sys.stderr)
                return 1
            print("%s makespan %d" % (label, m), file=sys.stderr)
            total += m
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print("SCORE: %d" % total)
    return 0


sys.exit(main())
