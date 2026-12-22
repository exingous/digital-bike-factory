import sys;sys.path.insert(0,sys.argv[1])
from train import *
W,th=pickle.load(open(sys.argv[1]+"/best.pkl","rb"))
def verify(d,kind):
    m,rel,due,col,wt,down,noise=d;S=fresh(d);X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64);log=np.zeros((2200,6))
    run(*d,tuple(S),kind,th,W if kind==6 else NON,-1,-1,X,c,log);n=int(log[0,0]);log=log[1:n+1]
    assert n==sum(len(MODELS[NAMES[a]]) for a in m)
    pos={};
    for j,s,y,w,t,f in log:
        j,s,y,w=map(int,(j,s,y,w));route=list(MODELS[NAMES[m[j]]]);k,prev=pos.get(j,(0,rel[j]))
        assert route[k]==s and t>=prev and f>t and SK[w,s]>0 and MS[y]==s; pos[j]=(k+1,f)
        assert (t<480) if w<20 else (t>=480); assert not down[y,0]<=t<down[y,1]
    for col_ in (2,3):
        for z in np.unique(log[:,col_]):
            r=log[log[:,col_]==z];r=r[r[:,4].argsort()];assert (r[1:,4]>=r[:-1,5]).all()
    assert all(pos[j]==(len(MODELS[NAMES[m[j]]]),S[2][j]) for j in range(len(m)))
for s in range(40): verify(day(2*10**6+s),6);verify(day(2*10**6+s),4)
a=evalp([day(1)]*4,6,N=W);assert (a==a[0]).all()
print("independent check: 80 simulated days obey every rule; same input gives same result")
def cmp(name,D,extra=()):
    e=evalp(D,4,th);v=evalp(D,6,N=W);x=v[:,0]-e[:,0]
    print(f"{name:34} on time: expert {e[:,1].mean():.1f}%  network {v[:,1].mean():.1f}%   score {e[:,0].mean():.1f} -> {v[:,0].mean():.1f} ({x.mean():+.1f} ±{1.96*x.std()/len(x)**.5:.1f}), better on {(x>0).mean():.0%}")
R=range(3*10**6,3*10**6+150)
cmp("normal",[day(s) for s in R])
def brk(d): d=[x.copy() for x in d]; d[5][5:8]=[120,360]; return tuple(d)
cmp("3 of 5 welders down for 4 h",[brk(day(s)) for s in R])
cmp("easier: 180 orders",[day(s,n=180) for s in R]); cmp("harder: 215 orders",[day(s,n=215) for s in R]); cmp("30% rush orders",[day(s,rush=.3) for s in R]); cmp("looser deadlines",[day(s,k=(2,6)) for s in R])
d=day(0);t=time.time();[play(d,6,N=W) for _ in range(50)];x=(time.time()-t)/50;print(f"network: {x*1000:.1f} ms per day of ~1100 choices")
# genetic algorithm: 18 linear weights on the same inputs
VAL=[day(5*10**5+s) for s in range(100)];TEST=[day(10**6+s) for s in range(300)];g=np.random.default_rng(0)
pop=[g.normal(0,1,18) for _ in range(60)];pop[0]=np.eye(18)[15]*3;t=time.time();best=(-1e9,None)
for G in range(40):
    if time.time()-t>50: break
    D=[day(6*10**7+G*20+s) for s in range(12)];sc=list(POOL.map(lambda w:np.mean([play(d,5,w)[0] for d in D]),pop));o=np.argsort(sc)[::-1][:12]
    if G%4==3:
        v=evalp(VAL,5,pop[o[0]])[:,0].mean();best=max(best,(v,tuple(pop[o[0]])))
    el=[pop[i] for i in o];pop=el[:4]+[np.where(g.random(18)<.5,el[g.integers(12)],el[g.integers(12)])+g.normal(0,.3*.95**G,18) for _ in range(56)]
r=evalp(TEST,5,np.array(best[1]));e=evalp(TEST,4,th);v=evalp(TEST,6,N=W)
print(f"GA, {G+1} generations: val {best[0]:.1f} test {r.mean(0).round(1)} | expert {e.mean(0).round(1)} | network {v.mean(0).round(1)}")
