"""Playbook + auditor. WHAT EVOLVES: the written knowledge each fresh agent starts from.

It is the playbook relay, except that a round which gains under 0.5% counts as stalled, and the next round is an audit:
the agent lists every design choice the task does not force and every limit the notes claim, tests them, and fixes what
pays off. Helper scripts in scratch/ are passed on with PLAYBOOK.md.
"""
from harnesses import playbook


def run(R):
    playbook.run(R, audit=True, min_gain=0.005, keep_scratch=True)
