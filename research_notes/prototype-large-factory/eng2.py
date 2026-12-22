import numpy as np, numba as nb
from fac import *
NF=18
def fresh(d):
    n=len(d[0]); return [np.zeros(n,np.int64),d[1].copy(),np.zeros(n),np.zeros(30),-np.ones(30,np.int64),np.zeros(40),np.zeros(2)]
def copy(s): return [x.copy() for x in s]
@nb.njit(cache=True,fastmath=True)
def feats(X,cands,nc,w,t,m,rel,due,col,wt,op,ready,mfree,mcol,qn,qw,fm,wfree):
    nfw=0
    for a in range(nc):
        j=cands[a];k=op[j];s=ROUTE[m[j],k];p=PT[m[j],k]/SK[w,s];rem=0.
        for z in range(k,NOP[m[j]]): rem+=PT[m[j],z]
        sl=due[j]-t-rem; su=0.
        if s==4:
            su=1.
            for y in range(30):
                if MS[y]==4 and mfree[y]<=t and mcol[y]==col[j]: su=0.
        ns=ROUTE[m[j],k+1] if k+1<NOP[m[j]] else -1
        x=X[a]
        x[0]=max(-2.,min(4.,sl/60)); x[1]=1. if sl<0 else 0.; x[2]=max(-3.,min(3.,sl/(rem+5)))
        x[3]=rem/60; x[4]=p/10; x[5]=(t-ready[j])/30; x[6]=su; x[7]=1. if wt[j]>1 else 0.
        x[8]=(NOP[m[j]]-k)/5; x[9]=SK[w,s]-1; x[10]=qw[s]/60; x[11]=qw[ns]/60 if ns>=0 else -.5
        x[12]=fm[ns]/3 if ns>=0 else -.5; x[13]=fm[s]/3
        x[14]=min(3.,max(0.,(t-due[j])/60)); x[15]=wt[j]/(p+8*su)*np.exp(-max(0.,sl)/20)*5
        x[16]=1. if s==8 or s==2 else 0.; x[17]=t/960
@nb.njit(cache=True,fastmath=True)
def net(X,nc,W1,b1,W2,b2,W3,b3,out):
    # DeepSets: each job is embedded, joins the average of the queue, then is scored
    H=W1.shape[1];E=np.zeros((nc,H),np.float32);M=np.zeros(H,np.float32)
    for a in range(nc):
        for i in range(NF):
            v=X[a,i]
            for h in range(H): E[a,h]+=v*W1[i,h]
        for h in range(H):
            E[a,h]=max(0.,E[a,h]+b1[h]);M[h]+=E[a,h]/nc
    G=W2.shape[1];c=b2.copy()
    for h in range(H):
        for g in range(G): c[g]+=M[h]*W2[H+h,g]
    for a in range(nc):
        o=b3[0];y=c.copy()
        for h in range(H):
            v=E[a,h]
            if v!=0:
                for g in range(G): y[g]+=v*W2[h,g]
        for g in range(G): o+=max(0.,y[g])*W3[g,0]
        out[a]=o
@nb.njit(cache=True,fastmath=True)
def run(m,rel,due,col,wt,down,noise,S,kind,th,N,stop,force,X,cands,log):
    """kind: 0 FIFO 1 EDD 2 SPT 3 slack 4 ATCS(th) 5 linear(th) 6 net 7 random. Returns nc if stopped, else -1."""
    op,ready,fin,mfree,mcol,wfree,cl=S; n=len(m);out=np.zeros(n+1,np.float32);qn=np.zeros(10);qw=np.zeros(10);fm=np.zeros(10)
    t=cl[0];cnt=int(cl[1]);left=0
    for j in range(n):
        if op[j]<NOP[m[j]]: left+=1
    while left>0:
        for wi in range(40):
            w=ORDER[wi]
            if wfree[w]>t: continue
            if SHIFT[w]==0 and t>=480: continue
            if SHIFT[w]==1 and t<480: continue
            fm[:]=0
            for y in range(30):
                if mfree[y]<=t and not(down[y,0]<=t<down[y,1]): fm[MS[y]]+=1
            nc=0
            for j in range(n):
                if ready[j]<=t and op[j]<NOP[m[j]]:
                    s=ROUTE[m[j],op[j]]
                    if SK[w,s]>0 and fm[s]>0: cands[nc]=j;nc+=1
            if nc==0: continue
            b=0
            if nc>1:
                if kind>=5 or cnt==stop:
                    qw[:]=0
                    for j in range(n):
                        if ready[j]<=t and op[j]<NOP[m[j]]: qw[ROUTE[m[j],op[j]]]+=PT[m[j],op[j]]
                    for s in range(10): qw[s]/=MACH_[s]
                    feats(X,cands,nc,w,t,m,rel,due,col,wt,op,ready,mfree,mcol,qn,qw,fm,wfree)
                if cnt==stop:
                    if force<0: cl[0]=t;cl[1]=cnt;return nc
                    if force>=1000:
                        b=force-1000;stop+=1;force=-1
                    else: b=force
                elif kind==6: net(X,nc,N[0],N[1][:,0],N[2],N[3][:,0],N[4],N[5][:,0],out);b=np.argmax(out[:nc])
                else:
                    best=-1e18
                    for a in range(nc):
                        j=cands[a]
                        if kind==0: v=-ready[j]
                        elif kind==1: v=-due[j]
                        elif kind==7: v=np.random.random()
                        elif kind==5:
                            v=0.
                            for i in range(NF): v+=th[i]*X[a,i]
                        else:
                            k=op[j];s=ROUTE[m[j],k];p=PT[m[j],k]/SK[w,s]
                            if kind==2: v=-p
                            else:
                                rem=0.
                                for z in range(k,NOP[m[j]]): rem+=PT[m[j],z]
                                sl=due[j]-t-rem*th[1]
                                if kind==3: v=-sl
                                else:
                                    su=0.
                                    if s==4:
                                        su=SETUP
                                        for y in range(30):
                                            if MS[y]==4 and mfree[y]<=t and mcol[y]==col[j]: su=0.
                                    if sl+rem*th[1]<-0 : v=wt[j]/(p+su)*th[2]
                                    else: v=wt[j]/(p+su)*np.exp(-max(0.,sl)/th[0])
                        if v>best: best=v;b=a
                cnt+=1
            j=cands[b];k=op[j];s=ROUTE[m[j],k];y=-1
            for z in range(30):
                if MS[z]==s and mfree[z]<=t and not(down[z,0]<=t<down[z,1]):
                    if y<0 or (mcol[z]==col[j] and mcol[y]!=col[j]): y=z
            dur=PT[m[j],k]/SK[w,s]*noise[j,k]+(SETUP if s==4 and mcol[y]!=col[j] else 0.)
            f=t+max(1.,np.rint(dur)); mfree[y]=f;wfree[w]=f;ready[j]=f;op[j]+=1
            if s==4: mcol[y]=col[j]
            if log.shape[0]>1: log[0,0]+=1;q=log[int(log[0,0])];q[0]=j;q[1]=s;q[2]=y;q[3]=w;q[4]=t;q[5]=f
            if op[j]==NOP[m[j]]: fin[j]=f;left-=1
        if left==0: break
        nt=1e18
        for j in range(n):
            if ready[j]>t and op[j]<NOP[m[j]]: nt=min(nt,ready[j])
        for z in range(30):
            if mfree[z]>t: nt=min(nt,mfree[z])
            if down[z,1]>t and down[z,1]<nt: nt=down[z,1]
        for z in range(40):
            if wfree[z]>t: nt=min(nt,wfree[z])
        if t<480: nt=min(nt,480.)
        t=np.ceil(nt)
        if t>1e6: return -9
    cl[0]=t;cl[1]=cnt
    return -1
MACH_=np.array(MACH,float); NOLOG=np.zeros((1,6)); Z=np.zeros((1,1),np.float32); NON=(Z,Z,Z,Z,Z,Z)
@nb.njit(cache=True)
def score(fin,due,wt):
    s=0.
    for j in range(len(fin)): s+=wt[j]*(1. if fin[j]<=due[j] else -min(1.,(fin[j]-due[j])/120))
    return 100*s/wt.sum()
def play(d,kind,th=np.zeros(18),N=NON):
    S=fresh(d);X=np.zeros((201,NF),np.float32);c=np.zeros(201,np.int64)
    r=run(*d,tuple(S),kind,th,N,-1,-1,X,c,NOLOG); assert r==-1,r
    return score(S[2],d[2],d[4]),(S[2]<=d[2]).mean()*100,S[6][1],S[6][0]
