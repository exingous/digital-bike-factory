"""How much room is left above the GA? A slow planner that sees the true arrivals tries 8 options x 4 replays at every choice."""
import sys;sys.path.insert(0,sys.argv[1])
from train2 import *
W,th=pickle.load(open(sys.argv[1]+"/rl1.pkl","rb"))
@nb.njit(cache=True,nogil=True)
def plan(d0,d1,d2,d3,d4,d5,d6,alt,S,th,N,K):
    X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64);X2=X.copy();c2=c.copy();L=np.zeros((1,6));k=0
    r=run(d0,d1,d2,d3,d4,d5,d6,S,5,th,N,0,-1,X,c,L)
    while r>0:
        v=np.zeros(r)
        for a in range(r):
            for i in range(NF): v[a]+=th[i]*X[a,i]
        o=np.argsort(-v);best=-1e18;b=o[0]
        for a in o[:K]:
            q=0.
            for z in range(alt.shape[0]):
                S2=(S[0].copy(),S[1].copy(),S[2].copy(),S[3].copy(),S[4].copy(),S[5].copy(),S[6].copy())
                run(d0,d1,d2,d3,d4,d5,alt[z],S2,5,th,N,k,a,X2,c2,L);q+=score(S2[2],d2,d4)
            if q>best+1e-9: best=q;b=a
        r=run(d0,d1,d2,d3,d4,d5,d6,S,5,th,N,k,1000+b,X,c,L);k+=1
def go(s):
    d=day(10**6+s);g=np.random.default_rng(s);S=fresh(d)
    plan(*d,np.stack([g.lognormal(0,.2,d[6].shape) for _ in range(2)]),tuple(S),th,NON,5)
    return score(S[2],d[2],d[4]),(S[2]<=d[2]).mean()*100
t=time.time();a=np.array(list(POOL.map(go,range(12))));b=evalp([day(10**6+s) for s in range(12)],5,th)
print("GA",b.mean(0).round(1),"slow planner",a.mean(0).round(1),"days better",(a[:,0]>b[:,0]).sum(),"/12",round(time.time()-t),"s")
