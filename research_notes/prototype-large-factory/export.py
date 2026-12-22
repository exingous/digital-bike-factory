import sys,json;sys.path.insert(0,sys.argv[1])
from train2 import *
_,th,CK=pickle.load(open(sys.argv[1]+"/show0.pkl","rb"));ga=pickle.load(open(sys.argv[1]+"/rl1.pkl","rb"))[1]
VAL=[day(5*10**5+s) for s in range(100)];expert=evalp(VAL,4,th)[:,0].mean();teacher=evalp(VAL,5,ga)[:,0].mean()
best=max(range(len(CK)),key=lambda i:CK[i][1]);NB=CK[best][2]
def rec(d,kind,N=NON):
    S=fresh(d);X=np.zeros((400,NF),np.float32);c=np.zeros(400,np.int64);L=np.zeros((2600,6));assert run(*d,tuple(S),kind,th,N,-1,-1,X,c,L)==-1
    return dict(log=L[1:int(L[0,0])+1].astype(int).tolist(),ontime=float((S[2]<=d[2]).mean()*100),score=float(score(S[2],d[2],d[4])))
def od(d): return [[int(a),int(b),int(c),int(w>1)] for a,b,c,w in zip(d[0],d[1],d[2],d[4])]
# a typical unseen day: the one whose AI-minus-expert gap is the median
T=[day(10**6+s) for s in range(300)];g=evalp(T,6,N=NB)[:,0]-evalp(T,4,th)[:,0];base=T[int(np.argsort(g)[150])]
def weld(d): d=[x.copy() for x in d];d[5][5]=[120,360];d[5][6]=[120,360];d[5][7]=[120,360];return tuple(d)
def rush(d):
    q=np.random.default_rng(5);m,r,due,col,w,down,no=d;n=12;m2=q.integers(0,12,n);r2=np.full(n,240.);du=r2+np.floor(PT[m2].sum(1)*1.8)
    i=np.argsort(np.r_[r,r2],kind="stable");f=lambda a,b:np.r_[a,b][i];return f(m,m2),f(r,r2),f(due,du),f(col,q.integers(0,5,n)),f(w,np.full(n,3.)),down,np.r_[no,q.lognormal(0,.2,(n,L))][i]
scen=[]
for nm,d in (("A normal day",base),("3 of 5 welding machines break at 10:00",weld(base)),("12 rush orders arrive at 12:00",rush(base))):
    dn=[[i,int(a),int(b)] for i,(a,b) in enumerate(d[5]) if b>0];scen.append(dict(name=nm,orders=od(d),down=dn,ai=rec(d,6,NB),ex=rec(d,4)));print(nm,"AI",scen[-1]["ai"]["ontime"],"expert",scen[-1]["ex"]["ontime"])
show=[0,1,2,best];show=sorted(set(i for i in show if i<=best));names={0:"Untrained",1:"First lesson"}
ck=[dict(name=names.get(i,f"Practice {i-1}"+(" (kept)" if i==best else "")),run=rec(base,6,CK[i][2])) for i in show];print([(c["name"],c["run"]["ontime"]) for c in ck])
curve=[[i,float(CK[i][1]),show.index(i) if i in show else -1] for i in range(len(CK))]
S=fresh(base);X=np.zeros((400,NF),np.float32);c=np.zeros(400,np.int64);dec=[];k=0;Lg=np.zeros((1,6));r=run(*base,tuple(S),6,th,NB,0,-1,X,c,Lg)
while r>0:
    out=np.zeros(401,np.float32);net(X,r,NB[0],NB[1][:,0],NB[2],NB[3][:,0],NB[4],NB[5][:,0],out);b=int(np.argmax(out[:r]));j=int(c[b])
    dec.append(dict(t=int(S[6][0]),j=j,s=int(ROUTE[base[0][j],S[0][j]]),b=b,c=c[:r].tolist(),X=np.round(X[:r].astype(float),4).tolist()));r=run(*base,tuple(S),6,th,NB,k,1000+b,X,c,Lg);k+=1
assert abs(score(S[2],base[2],base[4])-scen[0]["ai"]["score"])<1e-9
R=lambda a:np.round(a.astype(float),6).tolist()
facts=["time to spare","already late","spare time vs work","work left","length of this step","waited","paint change","rush order","steps left","worker is fast","queue here","queue at next step","next step has room","free machines","how late","urgency per minute","busy step","time of day"]
D=dict(steps=STEPS,mach=MACH,models=NAMES,facts=facts,scen=scen,ckpts=ck,curve=curve,expert=float(expert),teacher=float(teacher),dec=dec,net=dict(W1=R(NB[0]),b1=R(NB[1][:,0]),W2=R(NB[2]),b2=R(NB[3][:,0]),W3=R(NB[4]),b3=R(NB[5][:,0])))
h=open(sys.argv[1]+"/page.html").read().replace("/*DATA*/null",json.dumps(D,separators=(",",":")));open(sys.argv[2],"w").write(h);print(len(h)//1000,"kB",len(dec),"choices")
