import random, sys, os
def zw(n, s): return [1.0/((i+1)**s) for i in range(n)]
def pick(rng, items, cum, m):
    got=[]; 
    while len(got)<m:
        x=rng.choices(items, cum_weights=cum)[0]
        if x not in got: got.append(x)
    return got
def cumul(w):
    c=[];t=0
    for x in w: t+=x; c.append(t)
    return c
def g_zipf(rng,N,B):
    items=list(range(N)); rng.shuffle(items); c=cumul(zw(N,0.9))
    return [pick(rng,items,c,rng.choice([1,1,2,2,3,4])) for _ in range(B)]
def g_cluster(rng,N,B):
    items=list(range(N)); rng.shuffle(items); groups=[]; i=0
    while i<N:
        s=rng.randint(3,7); groups.append(items[i:i+s]); i+=s
    rng.shuffle(groups); c=cumul(zw(len(groups),0.8)); out=[]
    for _ in range(B):
        g=rng.choices(groups,cum_weights=c)[0]
        m=min(len(g),rng.randint(1,len(g)),5); b=rng.sample(g,m)
        if rng.random()<0.15:
            x=rng.randrange(N)
            if x not in b: b.append(x)
        out.append(b)
    return out
def g_phase(rng,N,B):
    W=max(12,N//6); allit=list(range(N)); rng.shuffle(allit); ws=allit[:W]; out=[]; left=0
    while len(out)<B:
        P=rng.randint(150,400)
        c=cumul(zw(W,0.7))
        for _ in range(P):
            out.append(pick(rng,ws,c,rng.choice([1,2,2,3,4])))
        k=int(W*0.6); keep=rng.sample(ws,W-k); rest=[x for x in allit if x not in keep]
        ws=keep+rng.sample(rest,k); rng.shuffle(ws)
    return out[:B]
def g_walk(rng,N,B):
    ids=list(range(N)); rng.shuffle(ids); adj=[set() for _ in range(N)]
    for i in range(1,N):
        p=rng.randint(max(0,i-8),i-1); adj[i].add(p); adj[p].add(i)
    for _ in range(N//4):
        a=rng.randrange(N); b=rng.randrange(N)
        if a!=b: adj[a].add(b); adj[b].add(a)
    cur=0; out=[]
    for _ in range(B):
        nb=sorted(adj[cur]); m=rng.randint(1,3)
        b=[cur]+rng.sample(nb,min(len(nb),m-1))
        out.append([ids[x] for x in b])
        cur = rng.randrange(N) if rng.random()<0.1 else rng.choice(nb)
    return out
def g_loop(rng,N,B):
    Lc=max(10,N//2); S=rng.sample(range(N),Lc); p=0; out=[]
    for t in range(B):
        m=rng.randint(1,5)
        b=[S[(p+j)%Lc] for j in range(m)]; p=(p+m)%Lc
        if rng.random()<0.1:
            b=[]
            while len(b)<m:
                x=rng.randrange(N)
                if x not in b: b.append(x)
        out.append(b)
        if t%600==599:
            for _ in range(Lc//5):
                i=rng.randrange(Lc); j=rng.randrange(Lc); S[i],S[j]=S[j],S[i]
    return out
def g_mix(rng,N,B):
    a=g_zipf(rng,N,B); b=g_cluster(rng,N,B); out=[]; i=0
    while len(out)<B:
        src=a if rng.random()<0.5 else b
        out.extend(src[i:i+200]); i+=200
    return out[:B]
G=dict(zipf=g_zipf,cluster=g_cluster,phase=g_phase,walk=g_walk,loop=g_loop,mix=g_mix)
def write(path,kind,N,B,S0,seed):
    rng=random.Random(seed); bs=G[kind](rng,N,B)
    with open(path,'w') as f:
        f.write(f"{N} {B} {S0} {B}\n")
        for b in bs: f.write(str(len(b))+" "+" ".join(map(str,b))+"\n")
H=[("zipf",200,4000,3),("cluster",240,4000,8),("phase",300,4000,2),("walk",256,4000,6),("loop",180,4000,1),
   ("mix",320,4000,20),("phase",150,4000,10),("cluster",400,4000,2),("walk",120,4000,30),("loop",300,4000,4)]
S=[("zipf",210,4000,4),("cluster",260,4000,7),("phase",280,4000,3),("walk",200,4000,8),("loop",220,4000,2),("mix",300,4000,15)]
if __name__=="__main__":
    d=os.path.dirname(os.path.abspath(__file__))
    for i,(k,N,B,S0) in enumerate(H): write(f"{d}/hidden/h{i+1}.txt",k,N,B,S0,7000+i)
    for i,(k,N,B,S0) in enumerate(S): write(f"{d}/files/samples/s{i+1}.txt",k,N,B,S0,31+i)
