"""How much slower are weeks with a big order book, and how many choices are the same choice twice?"""
from weeks import *
net=RULES["network"]
def ms(rs,f=8): G=[r.start() for r in rs]; t=time.time(); play_games([(g,net) for g in G],f); return 1000*(time.time()-t)/len(rs)
print("one week, half a day to 2 days:",round(ms([run(Y,w,220,"shops",(.5,2)) for w in range(16)]),1),"ms")
print("three weeks, 5 to 10 days:",round(ms([month(Y,w,1250) for w in range(16)]),1),"ms")
def same(r,label):
    o={}
    for i,d in enumerate(r.days,1):
        for x in d.orders: o[f"day {i} {x.id}"]=(x.model,x.colour,x.deadline,x.rush)
    S=r.start(); a=[];b=[]
    for m in range(60,1440*min(len(r.days),12),173):
        if m%1440>=960: continue
        S.play(net,stop_at=m); T=S.trios()
        if T: a.append(len(T)); b.append(len({(o[t.order],t.step,t.worker,t.machine,t.planned_minutes,t.paint_change_minutes) for t in T}))
    print(label,"options a choice",round(s.fmean(a)),"different ones",round(s.fmean(b)),"moments",len(a))
same(run(Y,3,220,"shops",(.5,2)),"short deadlines:"); same(month(Y,3,1250),"long deadlines:")
B=big(json.loads(json.dumps({**RAW,"orders_can_be_refused":False}))); print("double size, three weeks:",round(ms([month(B,w,2500) for w in range(8)]),1),"ms")
