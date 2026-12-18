# Autoresearch harnesses

Four general harnesses for hill-climbing hard optimisation tasks with Claude agents. Each harness is a loop that
starts agents, scores what they leave behind, and decides what the next agents see. Nothing in a harness knows what
the task is: a task is a folder with a goal, a starting solution and a scorer.

| Harness | What evolves | In short |
|---|---|---|
| `tree2` | The population of solutions | Keeps every solution; a UCT rule picks which two to build on next. A stuck branch is told to question an assumption. |
| `treeaudit` | Solutions, plus audit findings | `tree2`, but when the best score stalls (under 1% gain for two rounds) one agent audits the best solution, and its findings are shown to every later agent. |
| `playbook` | Written knowledge | One fresh agent per round, starting from the best solution and a `PLAYBOOK.md` it rewrites for the next agent. |
| `playbook_audit` | Written knowledge, plus audits | `playbook`, but a round that gains under 0.5% is followed by an audit round. Helper scripts in `scratch/` are passed on. |

An audit means: list every design choice the task does not force and every limit the notes claim, test them (costliest
first, one at a time), and keep whatever pays off, structural changes included.

## Quick start

Needs Python 3.10+, gcc/g++, and the `claude` command, signed in. **Run it in a container or a throwaway VM**: agents
get a shell, and are only asked, not forced, to stay in their working directory. Every run spends your Claude usage.

    python3 tests/mock.py      # all four loops with a fake agent, free, about a minute
    python3 tests/resume.py    # a run killed twice and resumed gives the same result

    python3 run.py --harness treeaudit --task tasks/kiln --budget 5 --model haiku

`--budget` is in dollars (what `claude` reports). Other options: `--max-calls` (default 40), `--target` (stop once
reached), `--out`, and `--start DIR --start-notes FILE` to start from a saved solution instead of the baseline. A run
that is interrupted can be resumed by running the same command with the same `--out`.

Results go to `runs/<task>/<harness>-<time>/`:
- `events.jsonl`: every score with the cost so far (best score against spend is the main comparison)
- `summary.json`: final best, cost, calls, and the cost at which each target in `task.json` was reached
- `best/`: the best solution
- `calls/NNN_role/`: each prompt, reply, and the files before scoring

To compare harnesses, run each on the same task with the same budget, more than once if you can: the first agent's
idea often decides a run, so single runs are noisy.

## Tasks included

| Task | Goal | Baseline | Notes |
|---|---|---|---|
| `kiln` | Schedule jobs on a made-up machine with a small scratch memory (Python) | 17309 | Best seen 4914 (500k tokens); a hidden reference reaches 6060 |
| `ring_shuttle` | Plan a shuttle and item layout on a ring (C++) | 6.42M | Best seen 1.78M; a reference reaches 1.98M |

Both score on hidden instances in `hidden/`, which agents are told not to look at. Lower is better on both.

## Add a task

    tasks/<name>/task.json   {"goal": "...", "editable": ["solve.py"], "direction": "lower" | "higher",
                              "targets": [..], "eval_timeout": 120}
    tasks/<name>/files/      starting state, copied into every agent's working directory
    tasks/<name>/eval.sh     runs in a clean copy of files/ plus the candidate's editable files; prints
                             "SCORE: <number>" only if the candidate is valid. $TASK_DIR is the task folder,
                             so hidden data can live outside files/.

Good tasks need many steps of improvement: a simple baseline, a score with no easy ceiling, and a scorer that cannot
be fooled (check outputs strictly, use hidden instances, limit CPU time rather than wall time).

## What we found (Haiku agents, one run per harness and task)

On two AtCoder heuristic contests (ahc027 and ahc038, 3M tokens per run), ranked among about 990 human entrants on the
contests' own test cases:

| | Vacuum route (ahc027) | Robot arm (ahc038) |
|---|---|---|
| Starting code | 645th | 491st |
| Playbook + auditor | 95th | 220th |
| Tree (first version) | 404th | 184th |
| Playbook | 222nd | 224th |
| No harness (independent tries, keep the best) | 118th | 233rd |

Playbook + auditor was the most consistent. Tree was the fastest on the arm but stuck to a weak first approach on the
route, and spent about 65% of its tokens on calls that returned unchanged code; `tree2` fixes that waste, and
`treeaudit` adds the auditor. `tree2` and `treeaudit` have so far only been tested with fake agents.

Caveats: one run each, contests are public so the model may remember solutions, and about 65-80k tokens of every
call went to fixed start-up cost.
