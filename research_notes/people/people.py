"""What can be learned about each worker from the jobs they did, and what each skill is worth. Throwaway."""
import collections, sys; sys.path.insert(0,"research_notes/orders")
from weeks import *
from bikefactory.simulator import JobEvent
net=RULES["expert"]; B=1250
def learn():
    """Speed of each worker at each step, estimated only from finished jobs, against the true one."""
    base={(m,st):x for m,v in Y.models.items() for st,x in v.minutes.items()}; seen=collections.defaultdict(list)
    r=month(Y,501,B); S=r.start(); S.play(net); model={}; 
    for i,d in enumerate(r.days,1):
        for o in d.orders: model[f"day {i} {o.id}"]=o.model
    at={}; per=[]
    for e in S.log():
        if not isinstance(e,JobEvent): continue
        k=(e.trio.order,e.trio.step)
        if e.what=="start": at[k]=e.minute if k not in at else None   # a job that was paused is left out
        elif e.what=="pause": at[k]=None
        elif e.what=="end" and at.get(k) is not None:
            took=e.minute-at[k]-e.trio.paint_change_minutes; seen[e.trio.worker,e.trio.step].append((e.minute//1440,base[model[e.trio.order],e.trio.step],took))
    true={(n,st):v for n,w in Y.workers.items() for st,v in w.speed.items()}
    print("skills",len(true),"used at all",len(seen),"| jobs per skill in 3 weeks: median",s.median(len(seen.get(k,[])) for k in true),"below 10:",sum(len(seen.get(k,[]))<10 for k in true))
    for days in (1,5,10,21):
        errs=[]; n=0
        for k,v in true.items():
            j=[x for x in seen.get(k,[]) if x[0]<days]
            if len(j)>=5: n+=1; errs.append(abs(sum(x[1] for x in j)/sum(max(x[2],1) for x in j)/v-1))
        print(f"after {days:2d} days: {n} of {len(true)} skills have 5 jobs; error of the speed: middle {s.median(errs):.1%}, 9 of 10 below {sorted(errs)[int(.9*len(errs))]:.1%}")
def worth(N):
    D=json.loads(Y.model_dump_json(exclude_none=True)); rs=[month(Y,w,B) for w in range(601,601+N)]
    def play(ds):
        g=[(Run(f,r.days,r.variation,r.breakdowns).start(),net) for f in map(Factory.model_validate,ds) for r in rs]; p=[x.profit/3 for x in play_games(g,6)]; return [p[i*N:(i+1)*N] for i in range(len(ds))]
    def d(a,b): x=[i-j for i,j in zip(a,b)]; return s.fmean(x),2.1*s.stdev(x)/N**.5
    names=list(D["workers"]); opts=[D]; tags=["as it is"]
    for n in names: q=copy.deepcopy(D); del q["workers"][n]; opts.append(q); tags.append(f"without {n}")
    for st in Y.steps:   # teach the step at speed 0.8 to two people of each shift who don't know it and know the fewest steps
        for sh in ("Morning","Evening"):
            c=sorted((n for n in names if D["workers"][n]["shift"]==sh and st not in D["workers"][n]["speed"]),key=lambda n:len(D["workers"][n]["speed"]))[:1]
            for n in c: q=copy.deepcopy(D); q["workers"][n]["speed"][st]=0.8; opts.append(q); tags.append(f"teach {n} {st}")
    p=play(opts); out=[(t,*d(x,p[0])) for t,x in zip(tags[1:],p[1:])]
    avg={n:s.fmean(w["speed"].values()) for n,w in D["workers"].items()}
    a=sorted((x for x in out if x[0].startswith("without")),key=lambda x:x[1])
    for t_,m,e in a[:6]+a[-8:]: n=t_.split()[1]; print(f"{t_:16s} {m:+7.0f} ± {e:5.0f} a week  steps {len(D['workers'][n]['speed'])}, average speed {avg[n]:.2f} {D['workers'][n]['speed']}")
    xs=[avg[t_.split()[1]] for t_,_,_ in a]; ys=[-m for _,m,_ in a]; print("does average speed tell the worth? correlation",round(s.correlation(xs,ys),2),"slowest three:",sorted(avg,key=avg.get)[:3],"their place among 40 (1 = least missed):",[[x[0].split()[1] for x in a[::-1]].index(n)+1 for n in sorted(avg,key=avg.get)[:3]])
    for t_,m,e in sorted((x for x in out if x[0].startswith("teach")),key=lambda x:-x[1])[:5]: print(f"{t_:26s} {m:+7.0f} ± {e:.0f}")
if __name__=="__main__":
    t=time.time(); learn(); worth(int(sys.argv[1])); print(round(time.time()-t),"s")
