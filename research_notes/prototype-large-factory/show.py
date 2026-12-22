import sys,time,pickle;sys.path.insert(0,sys.argv[1])
from concurrent.futures import ThreadPoolExecutor as TP
from eng import *
import torch;torch.set_num_threads(4);torch.manual_seed(int(sys.argv[5]))
T0=time.time();say=lambda *a:print(f"[{time.time()-T0:4.0f}s]",*a,flush=True)
@nb.njit(cache=True,nogil=True)
def playn(d0,d1,d2,d3,d4,d5,d6,S,kind,th,N):
    X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64)
    return run(d0,d1,d2,d3,d4,d5,d6,S,kind,th,N,-1,-1,X,c,np.zeros((1,6)))
@nb.njit(cache=True,nogil=True)
def label(d0,d1,d2,d3,d4,d5,noises,S,kind,th,N,stop,K,X,cands,Q,pick,rnd):
    r=run(d0,d1,d2,d3,d4,d5,noises[0],S,kind,th,N,stop,-1,X,cands,np.zeros((1,6)))
    if r<2: return r
    perm=np.argsort(rnd[:r]); k=min(K,r)
    X2=np.zeros((201,NF),np.float32);c2=np.zeros(201,np.int64)
    for a in range(k):
        pick[a]=perm[a]
        for z in range(noises.shape[0]):
            S2=(S[0].copy(),S[1].copy(),S[2].copy(),S[3].copy(),S[4].copy(),S[5].copy(),S[6].copy())
            run(d0,d1,d2,d3,d4,d5,noises[z],S2,kind,th,N,stop,perm[a],X2,c2,np.zeros((1,6)))
            Q[a]+=score(S2[2],d2,d4)*d4.sum()/100/noises.shape[0]
    return r
POOL=TP(6)
def evalp(D,kind,th=np.zeros(18),N=NON):
    def f(d):
        S=fresh(d);playn(*d,tuple(S),kind,th,N);return score(S[2],d[2],d[4]),(S[2]<=d[2]).mean()*100
    return np.array(list(POOL.map(f,D)))
CAP=48
def gen(seeds,kind,th,N,K,R):
    def f(s):
        g=np.random.default_rng(s);d=day(s);
        ns=np.stack([g.lognormal(0,.2,d[6].shape) for _ in range(R)])
        X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64);Q=np.zeros(K);pk=np.zeros(K,np.int64)
        r=label(*d[:6],ns,tuple(fresh(d)),kind,th,N,int(g.integers(0,1080)),K,X,c,Q,pk,g.random(201))
        if r<2 or r>CAP: return None
        k=min(K,r);return X[:r].copy(),pk[:k],Q[:k].astype(np.float32)
    return [x for x in POOL.map(f,seeds) if x]
class Net(torch.nn.Module):
    def __init__(s,H=32):
        super().__init__();s.a=torch.nn.Linear(NF,H);s.b=torch.nn.Linear(2*H,H);s.c=torch.nn.Linear(H,1)
        torch.nn.init.zeros_(s.c.weight)
    def forward(s,x,m):
        e=s.a(x).relu();M=(e*m[...,None]).sum(1)/m.sum(1)[:,None]
        return s.c(s.b(torch.cat([e,M[:,None].expand_as(e)],-1)).relu())[...,0]
    def np(s):
        f=lambda t:np.ascontiguousarray(t.detach().numpy().astype(np.float32))
        return (f(s.a.weight.T),f(s.a.bias[:,None]),f(s.b.weight.T),f(s.b.bias[:,None]),f(s.c.weight.T),f(s.c.bias[:,None]))
def pack(D):
    B=len(D);X=torch.zeros(B,CAP,NF);m=torch.zeros(B,CAP);q=torch.zeros(B,CAP);e=torch.zeros(B,CAP)
    for i,(x,p,v) in enumerate(D):
        X[i,:len(x)]=torch.from_numpy(x);m[i,:len(x)]=1;q[i,p]=torch.from_numpy(v-v.mean());e[i,p]=1
    return X,m,q,e
def fit(net,D,ep,lr=2e-3):
    X,m,q,e=pack(D);n=len(X);v=n//10;o=torch.optim.AdamW(net.parameters(),lr,weight_decay=1e-3);sch=torch.optim.lr_scheduler.CosineAnnealingLR(o,ep)
    def L(i):
        p=net(X[i],m[i]);p=p-(p*e[i]).sum(1,True)/e[i].sum(1,True)
        return (((p-q[i])*e[i])**2).sum()/e[i].sum()
    best=(1e9,None)
    for E in range(ep):
        for i in (torch.randperm(n-v)+v).split(256): o.zero_grad();L(i).backward();o.step()
        sch.step()
        with torch.no_grad(): l=L(torch.arange(v)).item()
        if l<best[0]: best=(l,{k:z.clone() for k,z in net.state_dict().items()})
    net.load_state_dict(best[1]); var=((q[:v]**2)*e[:v]).sum()/e[:v].sum()
    return 1-best[0]/var.item()
if __name__=="__main__":
    VAL=[day(5*10**5+s) for s in range(100)];TEST=[day(10**6+s) for s in range(300)]
    A=lambda k,a,b:np.array([k,a,b]+[0.]*15)
    grid=[(k,a,b) for k in (40,70,100,150,220,320) for a in (1.3,1.6,2,2.5,3) for b in (.02,.05,.3)]
    s=[(evalp(VAL,4,A(*g))[:,0].mean(),g) for g in grid];best=max(s);th=A(*best[1]);say("tuned expert rule",best)
    base=evalp(TEST,4,th);say("test expert",base.mean(0).round(2),"EDD",evalp(TEST,1,th).mean(0).round(1),"FIFO",evalp(TEST,0,th).mean(0).round(1))
    n1,n2,it=map(int,sys.argv[2:5]);net=Net();buf=[];kind,N=4,NON;cur=-1e9;hist=[]
    U=Net();torch.nn.init.normal_(U.c.weight,0,.3);W=U.np();CK=[('Untrained',evalp(VAL,6,N=W)[:,0].mean(),W,evalp(TEST,6,N=W).mean(0))]
    for k in range(it+1):
        D=gen(range(10**7*(k+1)+10**9*int(sys.argv[5]),10**7*(k+1)+10**9*int(sys.argv[5])+(n1 if k==0 else n2)),kind,th,N,8,3);say(f"round {k}: {len(D)} labelled decisions")
        buf=D if k<=1 else (buf+D)[-3*n2:]
        r2=fit(net,buf,40 if k==0 else 25,2e-3 if k==0 else 1e-3);W=net.np();v=evalp(VAL,6,N=W)[:,0].mean()
        say(f"   explained {r2:.3f}, validation {v:.2f} (expert {best[0]:.2f})")
        t=evalp(TEST,6,N=W);CK.append((f'Round {k}',v,W,t.mean(0)))
        if v>cur: cur=v;N=W;kind=6;pickle.dump((W,th,CK),open(sys.argv[1]+f"/show{sys.argv[5]}.pkl","wb"))
        d=t[:,0]-base[:,0]
        say(f"   TEST {t.mean(0).round(2)} vs expert {d.mean():+.2f} ±{1.96*d.std()/len(d)**.5:.2f}  wins {(d>0).mean():.0%}");hist.append((v,t.mean(0)))
    pickle.dump((N,th,CK),open(sys.argv[1]+f"/show{sys.argv[5]}.pkl","wb"));say("untrained",CK[0][1],CK[0][3])
