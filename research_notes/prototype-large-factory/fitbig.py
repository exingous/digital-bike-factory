import sys;sys.path.insert(0,sys.argv[1])
from train import *
torch.set_num_threads(2)
D=pickle.load(open(sys.argv[1]+"/bigdata.pkl","rb"));W0,th=pickle.load(open(sys.argv[1]+"/rl1.pkl","rb"))
VAL=[day(5*10**5+s) for s in range(200)];TEST=[day(10**6+s) for s in range(300)]
D=[(x,p,q.mean(1)) for x,p,q in D];X,m,q,e=pack(D);n=len(X);mask=(e-1)*1e6;tw=torch.tensor(th,dtype=torch.float32)
def clone(H,seed):
    torch.manual_seed(seed);net=Net(H);torch.nn.init.normal_(net.c.weight,0,.1);o=torch.optim.AdamW(net.parameters(),4e-3);y=((X@tw)+(m-1)*1e6).argmax(1)
    for E in range(8):
        for z in o.param_groups: z['lr']=4e-3 if E<6 else 8e-4
        for i in torch.randperm(n).split(256):
            l=torch.nn.functional.cross_entropy(net(X[i],m[i])+(m[i]-1)*1e6,y[i]);o.zero_grad();l.backward();o.step()
    return net
seed=int(sys.argv[2]);H=int(sys.argv[3]);net=clone(H,seed);base=evalp(TEST,5,th);bv=evalp(VAL,5,th)[:,0].mean();say(f"{n} moments; teacher val {bv:.2f}; clone val {evalp(VAL,6,N=net.np())[:,0].mean():.2f}")
hold=torch.arange(n//10);tr=torch.arange(n//10,n);q=q/q[e>0].std()
# temper the sharp clone so that a better option can win
with torch.no_grad(): s=net(X[:4000],m[:4000]);g=s.masked_fill(m[:4000]==0,-1e9).topk(2,1).values;T=(g[:,0]-g[:,1])[m[:4000].sum(1)>1].median();net.c.weight/=T;net.c.bias/=T
c0={k:z.clone() for k,z in net.state_dict().items()};best=(-1,)
with torch.no_grad(): lp0=torch.cat([torch.log_softmax(net(X[i],m[i])+mask[i],1) for i in torch.arange(n).split(4096)]);p0=lp0.exp()
for beta in (.03,.1):
    net.load_state_dict(c0);opt=torch.optim.AdamW(net.parameters(),1e-3,weight_decay=1e-3)
    for E in range(12):
        for i in tr[torch.randperm(len(tr))].split(512):
            lp=torch.log_softmax(net(X[i],m[i])+mask[i],1);p=lp.exp();loss=-(p*q[i]*e[i]).sum(1).mean()+beta*(p0[i]*(lp0[i]-lp)*e[i]).sum(1).mean();opt.zero_grad();loss.backward();opt.step()
        if E%2==1:
            with torch.no_grad():
                a=torch.log_softmax(net(X[hold],m[hold])+mask[hold],1).exp();gain=((a-p0[hold])*q[hold]*e[hold]).sum(1).mean().item()
            v=evalp(VAL,6,N=net.np())[:,0].mean();say(f"beta {beta} pass {E+1}: gain on held-out moments {gain:+.4f}, val {v:.2f}")
            if v>best[0]: best=(v,net.np())
pickle.dump((best[1],th),open(sys.argv[1]+f"/fb{seed}.pkl","wb"));t=evalp(TEST,6,N=best[1]);d=t[:,0]-base[:,0]
say(f"FINAL val {best[0]:.2f} test {t.mean(0).round(2)} vs teacher {base.mean(0).round(2)}: {d.mean():+.2f} ±{1.96*d.std()/len(d)**.5:.2f}, better on {(d>0).mean():.0%}")
