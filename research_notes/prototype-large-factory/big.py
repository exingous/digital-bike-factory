import sys;sys.path.insert(0,sys.argv[1])
from train2 import *
import eng2
W0,th=pickle.load(open(sys.argv[1]+"/rl1.pkl","rb"));K=4;R=4
@nb.njit(cache=True,nogil=True)
def tr(d0,d1,d2,d3,d4,d5,noises,S,th,N,stop,X,c,Q,pick):
    r=run(d0,d1,d2,d3,d4,d5,noises[0],S,5,th,N,stop,-1,X,c,np.zeros((1,6)))
    if r<2: return r
    v=np.zeros(r);X2=np.zeros((201,NF),np.float32);c2=np.zeros(201,np.int64)
    for a in range(r):
        for i in range(NF): v[a]+=th[i]*X[a,i]
    o=np.argsort(-v)
    for a in range(min(4,r)):
        pick[a]=o[a]
        for z in range(noises.shape[0]):
            S2=(S[0].copy(),S[1].copy(),S[2].copy(),S[3].copy(),S[4].copy(),S[5].copy(),S[6].copy())
            run(d0,d1,d2,d3,d4,d5,noises[z],S2,5,th,N,stop,o[a],X2,c2,np.zeros((1,6)));Q[a,z]=score(S2[2],d2,d4)*d4.sum()/100
    return r
def f(s):
    q=np.random.default_rng(s);d=day(s);ns=np.stack([q.lognormal(0,.2,d[6].shape) for _ in range(R)])
    X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64);Q=np.zeros((K,R));pk=np.zeros(K,np.int64)
    r=tr(*d[:6],ns,tuple(fresh(d)),th,NON,int(q.integers(0,1080)),X,c,Q,pk)
    if r<2 or r>CAP: return None
    k=min(K,r);return X[:r].copy(),pk[:k],Q[:k].astype(np.float32)
D=[];s=4*10**9
while time.time()-T0<float(sys.argv[2]):
    D+=[x for x in POOL.map(f,range(s,s+3000)) if x];s+=3000
say(len(D),"moments");pickle.dump(D,open(sys.argv[1]+"/bigdata.pkl","wb"))
A=np.array([q[1]-q[0] for _,_,q in D]);say(f"second choice minus first: mean {A.mean():+.3f}, noise of one replay {A.std(1).mean():.2f}, real spread {max(0,A.mean(1).var()-A.var(1,ddof=1).mean()/R)**.5:.2f}")
