"""Tree search (UCT over all solutions kept so far). WHAT EVOLVES: the population of solutions.

Every solution is kept; a rule that favours both good and little-explored solutions picks which ones to build on, two
agents per round. Agents see their ancestors' notes and what was already tried from the same point.

Changes from the first version, found in long runs:
1. A reply whose code equals a known solution is not a new node. It is recorded as a failed try on that solution, so
   copies no longer look unexplored and the next agent sees what was tried.
2. Gains under min_gain do not count as progress (re-scoring the same code moved scores by up to about 1.8%).
3. After `patience` tries without progress a node asks for a jump, not another push.
4. The first round opens several independent branches, so that one first idea cannot decide the whole tree.
"""
import hashlib, math
from core import Call

PROMPT = """You are extending one branch of a search tree. Your directory holds a solution that scores {score}.
{aim}

How this branch got here:
{lineage}

Approaches already tried from this same point by others (do something materially different):
{siblings}

End your reply with a section "SUMMARY": the idea, the measured result, why it did or did not work, in 5 lines or less."""
PUSH = "Push this solution further."
JUMP = "Its line of attack may be a dead end. Question an assumption it makes and try a different idea, even at first a worse one."

AUDIT = """The whole search has stalled, so you are its auditor, and you may also fix what you find.
1. List every design choice in this solution that the task does not force, and every limit the notes above claim.
2. Test them, the costliest first: relax one at a time and measure. A claimed limit counts only if it holds for every
   possible solution, not just for this design.
3. Implement whatever pays off, structural changes included, and leave your best valid solution in place.
Your SUMMARY is shown to every later agent, so state what you verified and what you refuted."""


def run(R, width=2, c=0.7, patience=2, min_gain=0.01, roots=2, audit=False, stall=2):
    """audit: when the best score has not moved by min_gain for `stall` rounds, one slot of the next round audits the
    best solution, and the auditors' findings are shown to every later agent."""
    def key(ws):
        return hashlib.sha256(b"\0".join((ws / f).read_bytes() if (ws / f).is_file() else b"" for f in R.task.editable)).hexdigest()

    nodes = [dict(ws=R.start_dir, score=R.start, parent=None, n=1, tries=[], key=key(R.start_dir), fails=0,
                  note="starting solution. " + R.notes)]

    def value(x):
        valid = [y for y in nodes if y["score"] is not None]
        return sum(not R.task.better(y["score"], x["score"]) for y in valid) / len(valid)

    def progress(new, old):
        return R.task.better(new, old) and (old is None or abs(new - old) >= min_gain * abs(old))

    def lineage(i):
        out = []
        while i is not None:
            out.append(f"- {nodes[i]['score']}: {nodes[i]['note']}")
            i = nodes[i]["parent"]
        return "\n".join(out[::-1][-6:])

    first, stale, findings = True, 0, []
    while True:
        before = R.best
        picks = []
        for _ in range(roots if first else width):
            total = sum(x["n"] for x in nodes)
            ok = [i for i, x in enumerate(nodes) if x["score"] is not None]
            i = 0 if first else max(ok, key=lambda k: value(nodes[k]) + c * math.sqrt(math.log(total + 1) / nodes[k]["n"]))
            nodes[i]["n"] += 1
            picks.append(i)
        first = False
        auditing = audit and stale >= stall
        if auditing:  # the last slot goes to the best solution, as an audit
            ok = [k for k, y in enumerate(nodes) if y["score"] is not None]
            best = [k for k in ok if not any(R.task.better(nodes[m]["score"], nodes[k]["score"]) for m in ok)][-1]
            nodes[best]["n"] += 1
            picks[-1] = best
            stale = 0
        calls = []
        for j, i in enumerate(picks):
            x = nodes[i]
            stuck = x["fails"] >= patience
            aim = AUDIT if auditing and j == len(picks) - 1 else JUMP if stuck else PUSH
            role = "audit" if aim is AUDIT else "jump" if stuck else "push"
            prompt = PROMPT.format(score=x["score"], aim=aim, lineage=lineage(i),
                                   siblings="\n".join(x["tries"][-10:]) or "- none")
            if findings:
                prompt += "\n\nFindings of earlier audits of this search (check before relying on them):\n" + "\n".join(findings[-3:])
            calls.append(Call(role, prompt, R.workspace(x["ws"])))
        for i, call, (text, score, _) in zip(picks, calls, R.agents(calls)):
            note = text.rsplit("SUMMARY", 1)[-1].strip(" :*#\n")[:700]
            if call.role == "audit":
                findings.append(f"- audit (result {score}): {note}")
            k = key(call.ws)
            same = next((y for y in nodes if y["key"] == k), None)
            nodes[i]["tries"].append(f"- {'no change kept' if same else score}: {note}")
            nodes[i]["fails"] = 0 if not same and progress(score, nodes[i]["score"]) else nodes[i]["fails"] + 1
            if not same:
                nodes.append(dict(ws=call.ws, score=score, parent=i, n=1, tries=[], key=k, fails=0, note=note))
        stale = 0 if R.best is not None and progress(R.best, before) else stale + 1
