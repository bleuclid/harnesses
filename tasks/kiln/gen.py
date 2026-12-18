"""Instance generator: python3 gen.py FAMILY SEED > instance.json
FAMILY in layered, grid, fft, forest."""
import json
import random
import sys


def kind_pick(r):
    x = r.random()
    return 0 if x < 0.55 else (1 if x < 0.82 else 2)


def osize(r):
    return r.choice([1, 2, 2, 3, 3, 4, 5, 6, 8, 10, 12, 14])


class B:
    def __init__(self, r):
        self.r = r
        self.ext = {}
        self.jobs = []

    def x(self, lo=2, hi=14):
        n = "x%d" % len(self.ext)
        self.ext[n] = self.r.randint(lo, hi)
        return n

    def job(self, ins):
        ins = list(dict.fromkeys(ins))[:3]
        n = "j%d" % len(self.jobs)
        self.jobs.append({"id": n, "kind": kind_pick(self.r), "out": osize(self.r), "ins": ins})
        return n

    def done(self, slack, extra_out=0.08):
        r = self.r
        used = set()
        for j in self.jobs:
            used.update(j["ins"])
        outs = [j["id"] for j in self.jobs if j["id"] not in used]
        for j in self.jobs:
            if j["id"] in used and r.random() < extra_out:
                outs.append(j["id"])
        size = dict(self.ext)
        for j in self.jobs:
            size[j["id"]] = j["out"]
        need = max(sum(size[i] for i in j["ins"]) + j["out"] for j in self.jobs)
        return {"W": need + slack, "ext": self.ext, "jobs": self.jobs, "outputs": outs}


def layered(seed):
    r = random.Random(seed)
    b = B(r)
    pool = [b.x() for _ in range(r.randint(24, 34))]
    layers = []
    for l in range(r.randint(14, 20)):
        w = r.randint(12, 20)
        cur = []
        for _ in range(w):
            ins = []
            for _ in range(r.choice([1, 2, 2, 3])):
                u = r.random()
                if l == 0 or u < 0.2:
                    ins.append(r.choice(pool))
                elif u < 0.85 or l == 1:
                    ins.append(r.choice(layers[l - 1]))
                else:
                    ins.append(r.choice(layers[l - 2]))
            cur.append(b.job(ins))
        layers.append(cur)
    return b.done(26)


def grid(seed):
    r = random.Random(seed)
    b = B(r)
    R, C = r.randint(12, 15), r.randint(18, 22)
    cw = [b.x(3, 10) for _ in range(C)]
    rw = [b.x(3, 10) for _ in range(R)]
    g = {}
    for i in range(R):
        for j in range(C):
            ins = []
            if i:
                ins.append(g[i - 1, j])
            if j:
                ins.append(g[i, j - 1])
            if i and j and r.random() < 0.5:
                ins.append(g[i - 1, j - 1])
            if len(ins) < 3 and r.random() < 0.6:
                ins.append(cw[j] if r.random() < 0.5 else rw[i])
            if not ins:
                ins.append(cw[j])
            g[i, j] = b.job(ins)
    return b.done(24)


def fft(seed):
    r = random.Random(seed)
    b = B(r)
    n = 32
    tw = [b.x(2, 6) for _ in range(8)]
    cur = [b.job([b.x(3, 12), b.x(3, 12)]) for _ in range(n)]
    for s in range(r.randint(5, 7)):
        bit = 1 << (s % 5)
        nxt = []
        for i in range(n):
            ins = [cur[i], cur[i ^ bit]]
            if r.random() < 0.5:
                ins.append(tw[(i + s) % 8])
            nxt.append(b.job(ins))
        cur = nxt
    return b.done(22, 0.0)


def forest(seed):
    r = random.Random(seed)
    b = B(r)
    pool = [b.x(3, 16) for _ in range(r.randint(34, 44))]
    hot = pool[:10]
    roots = []
    for _ in range(r.randint(48, 62)):
        leaves = []
        for _ in range(r.randint(4, 7)):
            leaves.append(r.choice(hot) if r.random() < 0.4 else r.choice(pool))
        leaves = list(dict.fromkeys(leaves))
        lvl = leaves
        while len(lvl) > 1:
            nxt = []
            k = 0
            while k < len(lvl):
                m = r.choice([2, 2, 3])
                grp = lvl[k:k + m]
                nxt.append(grp[0] if len(grp) == 1 else b.job(grp))
                k += m
            lvl = nxt
        roots.append(lvl[0])
    r.shuffle(roots)
    lvl = roots
    while len(lvl) > 1:
        nxt = []
        for k in range(0, len(lvl), 3):
            grp = lvl[k:k + 3]
            nxt.append(grp[0] if len(grp) == 1 else b.job(grp))
        lvl = nxt
    return b.done(24, 0.25)


FAM = {"layered": layered, "grid": grid, "fft": fft, "forest": forest}

if __name__ == "__main__":
    inst = FAM[sys.argv[1]](int(sys.argv[2]))
    inst["machine"] = {"units": [[2, 1, 3], [1, 2, 5], [1, 3, 7]], "ports": 4}
    json.dump(inst, sys.stdout)
