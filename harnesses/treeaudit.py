"""Tree + auditor: the fixed tree search (tree2), and when the best score stalls, one slot audits the best solution.
WHAT EVOLVES: the population of solutions, plus a short list of audit findings that every later agent sees.
Idea: Tree was fastest when its first approach was good; the auditor is what got the relay out of weak approaches.
"""
from harnesses import tree2


def run(R):
    tree2.run(R, audit=True)
