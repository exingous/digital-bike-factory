import sys;sys.path.insert(0,sys.argv[1])
import train as T; from train import *
seed=int(sys.argv[2]);torch.manual_seed(seed);torch.set_num_threads(1);T.POOL=TP(3);g=np.random.default_rng(seed)
VAL=[day(5*10**5+s) for s in range(100)];TEST=[day(10**6+s) for s in range(300)]
# 1. genetic algorithm = teacher
pop=[g.normal(0,1,18) for _ in range(60)];pop[0]=np.eye(18)[15]*3;best=(-1e9,None);G=0
while time.time()-T0<75:
    D=[day(6*10**7+10**6*seed+G*20+s) for s in range(12)];sc=list(T.POOL.map(lambda w:np.mean([play(d,5,w)[0] for d in D]),pop));o=np.argsort(sc)[::-1][:12]
    if G%4==3: v=evalp(VAL,5,pop[o[0]])[:,0].mean();best=max(best,(v,tuple(pop[o[0]])))
    el=[pop[i] for i in o];pop=el[:4]+[np.where(g.random(18)<.5,el[g.integers(12)],el[g.integers(12)])+g.normal(0,.3*.95**G,18) for _ in range(56)];G+=1
th=np.array(best[1]);base=evalp(TEST,5,th);say(f"GA {G} generations: val {best[0]:.2f} test {base.mean(0).round(2)}")
# 2. clone the teacher
@nb.njit(cache=True,nogil=True)
def peek(d0,d1,d2,d3,d4,d5,d6,S,kind,th,N,stop,X,c): return run(d0,d1,d2,d3,d4,d5,d6,S,kind,th,N,stop,-1,X,c,np.zeros((1,6)))
def one(s):
    q=np.random.default_rng(s);d=day(s);X=np.zeros((201,NF),np.float32);r=peek(*d,tuple(fresh(d)),5,th,NON,int(q.integers(0,1080)),X,np.zeros(201,np.int64))
    return X[:r].copy() if 2<=r<=CAP else None
C=[x for x in T.POOL.map(one,range(10**8*(seed+1),10**8*(seed+1)+16000)) if x is not None]
X=torch.zeros(len(C),CAP,NF);m=torch.zeros(len(C),CAP)
for i,x in enumerate(C): X[i,:len(x)]=torch.from_numpy(x);m[i,:len(x)]=1
y=((X@torch.tensor(th,dtype=torch.float32))+(m-1)*1e6).argmax(1)
net=Net(32);torch.nn.init.normal_(net.c.weight,0,.1);o=torch.optim.AdamW(net.parameters(),4e-3);n=len(X)
for E in range(25):
    if E==17:
        for z in o.param_groups: z['lr']=8e-4
    for i in torch.randperm(n).split(256):
        l=torch.nn.functional.cross_entropy(net(X[i],m[i])+(m[i]-1)*1e6,y[i]);o.zero_grad();l.backward();o.step()
N=net.np();cur=evalp(VAL,6,N=N)[:,0].mean();t=evalp(TEST,6,N=N);say(f"clone of GA: loss {l.item():.3f} val {cur:.2f} test {t.mean(0).round(2)}")
# 3. reinforcement: try the network's favourite options, keep what really worked
@nb.njit(cache=True,nogil=True)
def tryit(d0,d1,d2,d3,d4,d5,noises,S,N,stop,K,X,cands,Q,pick):
    th=np.zeros(18);r=run(d0,d1,d2,d3,d4,d5,noises[0],S,6,th,N,stop,-1,X,cands,np.zeros((1,6)))
    if r<2: return r
    out=np.zeros(201,np.float32);net_(X,r,N,out);perm=np.argsort(-out[:r]);X2=np.zeros((201,NF),np.float32);c2=np.zeros(201,np.int64)
    for a in range(min(K,r)):
        pick[a]=perm[a]
        for z in range(noises.shape[0]):
            S2=(S[0].copy(),S[1].copy(),S[2].copy(),S[3].copy(),S[4].copy(),S[5].copy(),S[6].copy())
            run(d0,d1,d2,d3,d4,d5,noises[z],S2,6,th,N,stop,perm[a],X2,c2,np.zeros((1,6)));Q[a]+=score(S2[2],d2,d4)*d4.sum()/100/noises.shape[0]
    return r
import eng
netf=eng.net
@nb.njit(nogil=True)
def net_(X,r,N,out): netf(X,r,N[0],N[1][:,0],N[2],N[3][:,0],N[4],N[5][:,0],out)
def exp(s):
    q=np.random.default_rng(s);d=day(s);ns=np.stack([q.lognormal(0,.2,d[6].shape) for _ in range(3)])
    X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64);Q=np.zeros(5);pk=np.zeros(5,np.int64)
    r=tryit(*d[:6],ns,tuple(fresh(d)),N,int(q.integers(0,1080)),5,X,c,Q,pk)
    if r<2 or r>CAP: return None
    k=min(5,r);return X[:r].copy(),pk[:k],Q[:k].astype(np.float32)
s0=2*10**9+seed*10**8;opt=torch.optim.Adam(net.parameters(),5e-4);buf=[];R=0
while time.time()-T0<float(sys.argv[3]):
    D=[x for x in T.POOL.map(exp,range(s0,s0+2500)) if x];s0+=2500;buf=(buf+D)[-10000:]
    X,m,q,e=pack(buf);mask=(e-1)*1e6
    old={k:z.clone() for k,z in net.state_dict().items()}
    with torch.no_grad(): lp0=torch.log_softmax(net(X,m)+mask,1);p0=lp0.exp()
    A=q-(p0*q).sum(1,True); A=(A/A[e>0].std()).clamp(-3,3)
    for E in range(6):
        for i in torch.randperm(len(X)).split(512):
            lp=torch.log_softmax(net(X[i],m[i])+mask[i],1);p=lp.exp()
            loss=-(p*A[i]*e[i]).sum(1).mean()+.3*(p0[i]*(lp0[i]-lp)*e[i]).sum(1).mean()
            opt.zero_grad();loss.backward();opt.step()
    W=net.np();v=evalp(VAL,6,N=W)[:,0].mean();R+=1
    ok=v>cur-.15
    if ok: N=W
    else: net.load_state_dict(old)
    if v>cur: cur=v;pickle.dump((W,th),open(sys.argv[1]+f"/rl{seed}.pkl","wb"))
    say(f"round {R}: val {v:.2f} {'kept' if ok else 'undone'}")
N=pickle.load(open(sys.argv[1]+f"/rl{seed}.pkl","rb"))[0]
t=evalp(TEST,6,N=N);d=t[:,0]-base[:,0];say(f"FINAL test: network {t.mean(0).round(2)} vs GA {base.mean(0).round(2)}: {d.mean():+.2f} ±{1.96*d.std()/len(d)**.5:.2f}, better on {(d>0).mean():.0%}")
