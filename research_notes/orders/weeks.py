"""Orders arrive in big batches and are due in 5 to 10 working days (7 to 14 calendar days). Throwaway."""
from big import *
def month(f,w,bikes_a_week,weeks=3,tail=6,monday=0.7,due=(5,10),express=(1,3),sizes="shops",sort=None):
    new=f.new_orders; until=minute_of_day(new.last_arrival)-minute_of_day(f.opens); op=open_minutes(f); luck=random.Random(f"weeks {w}"); days=[[] for _ in range(5*weeks)]
    for k in range(weeks):
        n=0
        while n<bikes_a_week:
            q=min(luck.choices(*SIZES[sizes])[0],bikes_a_week-n); n+=q; first=luck.random()<monday
            d,r=(0,0) if first else (luck.randrange(5),luck.randint(1,until)); rush=luck.random()*100<new.rush_percent
            lo,hi=express if rush else due; days[5*k+d].append((r,luck.choice(list(f.models)),luck.choice(new.colours),rush,round((lo+luck.random()*(hi-lo))*op),q))
    out=[]
    for i,os in enumerate(days):
        o=[]; os.sort(key=lambda x:x[0])
        for r,m,c,rush,wait,q in os:
            for _ in range(q): o.append(dict(id=f"O{len(o)+1}",model=m,quantity=1,release=r,deadline=after_open_minutes(f,r,wait),colour=c,rush=rush))
        out.append(Day.model_validate(dict(id=f"m-{w}-{i}",seed=w,orders=o),context={"factory":f}))
    ds=(*out,*(Day(id=f"m-{w}-t{i}",seed=w,orders=()) for i in range(tail)))
    return Run(f,ds,draw_variation(f,ds,f"weeks {w}"),draw_breakdowns(f,f"weeks {w}",len(ds)-1))
Y=F.model_copy(update={"orders_can_be_refused":False})
if __name__=="__main__":
    for b,rn in ((1100,("network",)),(1100,("genetic",)),(1100,("expert",))):
        t=time.time(); rs=[month(Y,w,b) for w in range(1,7)]; t1=time.time(); g=play_games([(r.start(),RULES[rn[0]]) for r in rs],6)
        print(b,rn[0],"profit",round(s.fmean(x.profit for x in g)),"on time",f"{s.fmean(x.on_time for x in g):.1%}","colour changes",round(s.fmean(x.colour_changes for x in g)),"hours in factory",round(s.fmean(x.hours_in_factory for x in g)),f"make {t1-t:.0f}s play {time.time()-t1:.1f}s for 6",flush=True)
