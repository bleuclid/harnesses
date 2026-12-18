"""Checker for the Kiln machine. check(inst, text) -> makespan, or raises Bad."""
import json
import sys

UNITS = [(2, 1, 3), (1, 2, 5), (1, 3, 7)]  # per kind: (count, busy cycles, latency)
PORTS = 4
MAXT = 1000000
MAXOPS = 30000
INF = 1 << 60
OPS = ("RUN", "LOAD", "STORE", "FREE")


class Bad(Exception):
    pass


def dur(size):
    return 2 + (size + 3) // 4


def check(inst, text):
    W = inst["W"]
    size = dict(inst["ext"])
    jobs = {}
    for j in inst["jobs"]:
        jobs[j["id"]] = j
        size[j["id"]] = j["out"]
    ops = []
    for n, ln in enumerate(text.splitlines()):
        p = ln.split()
        if not p:
            continue
        if len(p) != 3 or not p[0].isdigit() or p[1] not in OPS or p[2] not in size:
            raise Bad("line %d malformed: %r" % (n + 1, ln[:60]))
        t = int(p[0])
        if t > MAXT:
            raise Bad("time too large")
        if p[1] == "RUN" and p[2] not in jobs:
            raise Bad("RUN of non-job %s" % p[2])
        ops.append((t, 1 if p[1] == "FREE" else 0, len(ops), p[1], p[2]))
        if len(ops) > MAXOPS:
            raise Bad("too many ops")
    ops.sort()

    res = {}  # item -> (alloc, ready)
    main_ready = {k: 0 for k in inst["ext"]}
    ports = {}
    kind_iv = [[], [], []]
    bus = []
    cap = []
    makespan = 0

    def use_ports(t, n):
        ports[t] = ports.get(t, 0) + n
        if ports[t] > PORTS:
            raise Bad("read ports exceeded at %d" % t)

    for t, _, _, op, name in ops:
        if op == "RUN":
            j = jobs[name]
            if name in res:
                raise Bad("RUN %s: already resident at %d" % (name, t))
            ins = set(j["ins"])
            for i in ins:
                if i not in res or res[i][1] > t:
                    raise Bad("RUN %s at %d: input %s not ready" % (name, t, i))
            use_ports(t, len(ins))
            cnt, ii, lat = UNITS[j["kind"]]
            kind_iv[j["kind"]].append((t, t + ii))
            res[name] = (t, t + lat)
            makespan = max(makespan, t + lat)
        elif op == "LOAD":
            if name in res:
                raise Bad("LOAD %s: already resident at %d" % (name, t))
            if name not in main_ready or main_ready[name] > t:
                raise Bad("LOAD %s at %d: not in main memory yet" % (name, t))
            d = dur(size[name])
            bus.append((t, t + d))
            res[name] = (t, t + d)
            makespan = max(makespan, t + d)
        elif op == "STORE":
            if name not in res or res[name][1] > t:
                raise Bad("STORE %s at %d: not resident/ready" % (name, t))
            use_ports(t, 1)
            d = dur(size[name])
            bus.append((t, t + d))
            main_ready[name] = min(main_ready.get(name, INF), t + d)
            makespan = max(makespan, t + d)
        else:
            if name not in res or res[name][1] > t:
                raise Bad("FREE %s at %d: not resident/ready" % (name, t))
            cap.append((res[name][0], size[name]))
            cap.append((t + 1, -size[name]))
            del res[name]
    for name, (a, _) in res.items():
        cap.append((a, size[name]))

    for o in inst["outputs"]:
        if o not in main_ready:
            raise Bad("output %s never stored" % o)

    cap.sort()
    cur = 0
    i = 0
    while i < len(cap):
        tt = cap[i][0]
        while i < len(cap) and cap[i][0] == tt:
            cur += cap[i][1]
            i += 1
        if cur > W:
            raise Bad("scratch overflow at %d: %d > %d" % (tt, cur, W))

    bus.sort()
    for a, b in zip(bus, bus[1:]):
        if b[0] < a[1]:
            raise Bad("bus overlap at %d" % b[0])
    for k in range(3):
        ev = []
        for s, e in kind_iv[k]:
            ev.append((s, 1))
            ev.append((e, -1))
        ev.sort(key=lambda x: (x[0], x[1]))  # ends before starts at equal time
        cur = 0
        for tt, d in ev:
            cur += d
            if cur > UNITS[k][0]:
                raise Bad("too many kind-%d jobs running at %d" % (k, tt))
    return makespan


def main():
    inst = json.load(open(sys.argv[1]))
    text = open(sys.argv[2]).read() if len(sys.argv) > 2 else sys.stdin.read()
    try:
        print("OK makespan", check(inst, text))
    except Bad as e:
        print("INVALID:", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
