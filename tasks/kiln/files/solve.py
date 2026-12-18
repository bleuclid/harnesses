"""Baseline: run jobs one at a time, load every input, store every result."""
import json
import sys


def main():
    inst = json.load(open(sys.argv[1]))
    size = dict(inst["ext"])
    for j in inst["jobs"]:
        size[j["id"]] = j["out"]
    UNITS = [(2, 1, 3), (1, 2, 5), (1, 3, 7)]

    def dur(s):
        return 2 + (s + 3) // 4

    out = []
    t = 0
    for j in inst["jobs"]:  # job list is in dependency order
        ins = list(dict.fromkeys(j["ins"]))
        for i in ins:
            out.append("%d LOAD %s" % (t, i))
            t += dur(size[i])
        out.append("%d RUN %s" % (t, j["id"]))
        t += UNITS[j["kind"]][2]
        out.append("%d STORE %s" % (t, j["id"]))
        for i in ins:
            out.append("%d FREE %s" % (t, i))
        out.append("%d FREE %s" % (t, j["id"]))
        t += dur(size[j["id"]])
    print("\n".join(out))


main()
