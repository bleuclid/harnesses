import os, re, subprocess, sys, tempfile, resource, shutil
BANNED = re.compile(r'#\s*include\b(?!\s*<(\w+(\.h)?|bits/stdc\+\+\.h)>)|#\s*/[*/]|#\s*include_next|__has_include|__FILE__|\.incbin|#\s*embed|\?\?=|%:|chrono|clock|\btime\s*\(|gettimeofday|rdtsc|__rdtsc|<ctime>|<time\.h>|random_device|getrusage|fstream|fopen|freopen|\bopen\s*\(|system\s*\(|popen|\bexec[lv]|fork|dlopen|thread|async|<unistd\.h>|__asm|\basm\b|getenv|\bmmap\b|sleep', re.S)
CPU_LIMIT = 2
def load(path):
    with open(path) as f: toks = f.read().split()
    N, B, S0, maxsw = map(int, toks[:4]); p = 4; batches = []
    for _ in range(B):
        m = int(toks[p]); batches.append([int(x) for x in toks[p+1:p+1+m]]); p += 1+m
    return N, B, S0, maxsw, batches
def dist(N, a, b):
    d = abs(a-b); return min(d, N-d)
def evaluate(inst, out):
    """Return total cost, or raise ValueError describing the first violation."""
    N, B, S0, maxsw, batches = inst
    try: t = [int(x) for x in out.split()]
    except Exception: raise ValueError("non-integer output")
    p = 0
    if len(t) < N: raise ValueError("short output")
    at = t[:N]; p = N
    if sorted(at) != list(range(N)): raise ValueError("layout is not a permutation")
    sl = [0]*N
    for s, x in enumerate(at): sl[x] = s
    head = 0; cost = 0; used = 0
    for bi, b in enumerate(batches):
        if p >= len(t): raise ValueError("short output")
        k = t[p]; p += 1
        if k < 0 or used + k > maxsw: raise ValueError("too many swaps")
        used += k
        if p + 2*k > len(t): raise ValueError("short output")
        for _ in range(k):
            a, c = t[p], t[p+1]; p += 2
            if not (0 <= a < N and 0 <= c < N) or a == c: raise ValueError("bad swap")
            cost += S0 + dist(N, a, c)
            x, y = at[a], at[c]; at[a], at[c] = y, x; sl[y] = a; sl[x] = c
        m = len(b)
        if p + m > len(t): raise ValueError("short output")
        od = t[p:p+m]; p += m
        if sorted(od) != sorted(b): raise ValueError("service order is not the batch")
        for x in od:
            s = sl[x]; cost += dist(N, head, s); head = s
    if p != len(t): raise ValueError("trailing output")
    return cost
def build(src, workdir):
    s = open(src).read()
    s = s.replace("\\\n", "")
    if BANNED.search(s): raise ValueError("source uses a banned token: " + BANNED.search(s).group(0))
    exe = os.path.join(workdir, "solver")
    r = subprocess.run(["g++", "-O2", "-std=c++17", "-o", exe, src], capture_output=True, text=True, timeout=90)
    if r.returncode: raise ValueError("compile error: " + r.stderr[:500])
    return exe
def run_solver(exe, inpath, workdir):
    def lim():
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_LIMIT, CPU_LIMIT + 1))
        resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 26, 1 << 26))
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64)) if False else None
    with open(inpath) as fi:
        r = subprocess.run([exe], stdin=fi, capture_output=True, text=True, cwd=workdir, preexec_fn=lim, timeout=30,
                           env={"PATH": "/usr/bin:/bin"})
    if r.returncode: raise ValueError("solver exit code %d (CPU limit %ds?)" % (r.returncode, CPU_LIMIT))
    return r.stdout
def run_all(src, files, verbose=True):
    tot = 0
    with tempfile.TemporaryDirectory() as wd:
        exe = build(os.path.abspath(src), wd)
        for f in files:
            inst = load(f); sandbox = tempfile.mkdtemp(dir=wd)
            c = evaluate(inst, run_solver(exe, f, sandbox)); tot += c
            if verbose: print("%s cost %d" % (os.path.basename(f), c), file=sys.stderr)
    return tot

if __name__ == "__main__":
    import glob
    src = sys.argv[1] if len(sys.argv) > 1 else "solve.cpp"
    here = os.path.dirname(os.path.abspath(__file__))
    try: print("TOTAL: %d" % run_all(src, sorted(glob.glob(here + "/samples/s*.txt"))))
    except Exception as e: print("INVALID:", e); sys.exit(1)
