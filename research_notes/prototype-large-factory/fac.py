"""Throwaway: factory B. 10 steps, 30 machines, 40 workers in 2 shifts, 12 models, 200 orders."""
import numpy as np
STEPS=["Cut","Bend","Weld","Sand","Paint","Decals","Wheels","Drivetrain","Assemble","Test"]
MACH=[3,2,5,3,3,2,3,3,4,2]; MS=np.array([s for s,k in enumerate(MACH) for _ in range(k)])
MODELS={ # step:minutes, in route order
"City":   {0:8,1:6,2:14,3:7,4:10,6:9,7:9,8:14,9:5},
"Kids":   {0:5,2:8,4:8,5:5,6:6,8:9,9:4},
"Road":   {0:7,2:15,3:10,4:11,5:6,6:10,7:12,8:13,9:7},
"Gravel": {0:8,2:15,3:8,4:10,6:10,7:12,8:14,9:7},
"Mountain":{0:9,1:8,2:18,3:8,4:10,6:11,7:13,8:16,9:8},
"E-City": {0:9,1:7,2:16,4:11,6:10,7:16,8:20,9:10},
"E-Mountain":{0:10,1:9,2:20,3:9,4:11,6:12,7:17,8:21,9:11},
"Cargo":  {0:12,1:12,2:24,3:10,4:14,6:12,7:12,8:20,9:8},
"Folding":{0:9,1:12,2:14,4:9,5:4,6:7,8:18,9:7},
"Tandem": {0:11,1:9,2:22,3:9,4:14,5:6,6:10,7:15,8:19,9:8},
"BMX":    {0:6,1:7,2:12,4:8,5:6,6:7,8:9},
"Race":   {0:7,2:13,3:14,4:12,5:8,6:12,7:14,8:15,9:10}}
NAMES=list(MODELS); MIX=np.array([18,14,9,8,10,10,5,5,6,3,7,5.]);MIX/=MIX.sum()
L=10; ROUTE=-np.ones((12,L),np.int64); PT=np.zeros((12,L)); NOP=np.zeros(12,np.int64)
for i,m in enumerate(NAMES):
    NOP[i]=len(MODELS[m])
    for k,(s,p) in enumerate(MODELS[m].items()): ROUTE[i,k]=s; PT[i,k]=p
r=np.random.default_rng(7); SK=np.zeros((40,10))
need=np.array([.6,.45,1.35,.6,.95,.3,.9,.95,1.45,.6])
for sh in range(2):
    base=[0,1,2,2,2,2,3,4,4,5,6,6,7,7,8,8,8,8,9,4]
    for i,s in enumerate(base):
        w=sh*20+i; SK[w,s]=r.choice([1.,1.1,1.2,1.3])
        for z in r.choice(10,r.integers(1,4),replace=False,p=need/need.sum()):
            if SK[w,z]==0: SK[w,z]=r.choice([.7,.8,.9,1.])
SHIFT=np.array([0]*20+[1]*20); ORDER=np.argsort((SK>0).sum(1)+np.arange(40)*1e-3)
SETUP=8.
def day(seed,n=200,k=(1.5,4.),rush=.1,brk=5,span=840):
    g=np.random.default_rng(seed); m=g.choice(12,n,p=MIX); rel=np.floor(np.sort(g.uniform(0,span,n)));rel[:15]=0
    work=PT[m].sum(1); ru=g.random(n)<rush
    due=rel+np.floor(work*np.where(ru,g.uniform(1.2,1.8,n),g.uniform(*k,n)))
    col=g.integers(0,5,n); w=np.where(ru,3.,1.)
    down=np.full((30,2),-1.)
    for x in g.choice(30,brk,replace=False): s=g.uniform(0,800); down[x]=s,s+g.uniform(40,120)
    noise=g.lognormal(0,.2,(n,L))
    return m,rel,due,col,w,down,noise
