"""Solo agent with fresh context each round. WHAT EVOLVES: the written knowledge it starts from.

The cheapest of the five, and the control for EAT: if it ties EAT, then fresh context plus good notes was doing the
work and restructuring the team was not. The worker rewrites (not appends to) a short playbook as it finishes.
"""
import shutil
from core import Call

PROMPT = """You are round {n} of a relay. Nobody remembers earlier rounds; PLAYBOOK.md is all that survives.
Your directory holds the best solution so far, which scores {best}. Rounds in a row without progress: {stale}.

# PLAYBOOK.md
{book}

Improve the score.{push} Before you finish, REWRITE PLAYBOOK.md in under 60 lines, for someone starting cold:
1. What is known for certain, with numbers and how it was verified (include a bound on the best possible score if you can prove one).
2. What failed, and the actual reason.
3. Assumptions nobody has tested yet.
4. The most promising next experiment.
Correct or delete anything that you found to be wrong."""
PUSH = """ The current approach has stalled, so do not polish it. Pick the untested assumption in the playbook that would
matter most if it were false, and test that first."""


AUDIT = """The relay has stalled, so this round is an audit, and you may also fix what you find.
1. List every design choice in the current solution that the task does not force, and every limit the playbook claims.
2. Test them, the costliest first: relax one at a time and measure. A claimed limit counts only if it holds for every
   possible solution, not just for this design.
3. Implement whatever pays off, structural changes included, and leave your best valid solution in place."""


def run(R, audit=False, min_gain=0.0, keep_scratch=False, audit_rounds=()):
    """min_gain: relative gain below which a round counts as stalled. keep_scratch: pass the folder scratch/ on."""
    last = None
    book, stale, n = R.notes or "(empty: you are first)", 0, 0
    while True:
        n += 1
        before = R.best
        ws = R.workspace(R.best_dir)
        (ws / "PLAYBOOK.md").write_text(book)
        if keep_scratch:
            if last and (last / "scratch").is_dir():
                shutil.copytree(last / "scratch", ws / "scratch", dirs_exist_ok=True)
            (ws / "scratch").mkdir(exist_ok=True)
        auditing = (audit and stale) or n in audit_rounds
        push = "\n\n" + AUDIT + "\n\n" if auditing else PUSH if stale else ""
        if keep_scratch:
            push += " Only PLAYBOOK.md and the folder scratch/ are passed on: keep helper scripts there and list them."
        R.agents([Call("audit" if auditing else "relay",
                       PROMPT.format(n=n, best=before, stale=stale, book=book, push=push), ws)])
        book = (ws / "PLAYBOOK.md").read_text()[:8000]
        stale = 0 if R.task.better(R.best, before) and abs(R.best - before) >= min_gain * abs(before) else stale + 1
        last = ws
