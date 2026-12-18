import sys, time
from pathlib import Path
from core import Task

task, ws = Task(sys.argv[1]), Path(sys.argv[2])
score, log = task.score(ws)
print(log.strip())
print("OFFICIAL SCORE:", score if score is not None else "INVALID")
with open(ws / ".score_log", "a") as f:
    f.write(f"{time.time():.1f} {score}\n")
