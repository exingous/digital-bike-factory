"""The large factory: twice the machines, people, carts and orders of data/factory.json. Throwaway."""
import json, copy, random
from bikefactory.factory import Factory
from packs import *
RAW=json.load(open("data/factory.json"))
SQ="""# # # # # # # # # # # # # # # # # # #
# . C1 C2 C3 C4 B1 B2 . . W1 W2 W3 W4 W5 W6 . . #
IN . . . . . . . . . . . . . . . . . #
# . C5 c C6 . B3 b B4 . W7 W8 w W9 W10 . . . #
# . H1 H2 H3 H4 D1 D2 . . P1 P2 P3 P4 S1 S2 S3 . #
# . . . . . . . . . . . . . . . . . #
# . H5 h H6 . D3 d D4 . P5 p P6 S4 s S5 S6 . #
# . T1 T2 T3 . A1 A2 A3 . A4 A5 R1 R2 R3 R4 . . #
OUT . . . . . . . . . . . . . . . . . #
# . T4 t . . A6 a A7 . A8 . R5 r R6 . . . #
# # # # # # # # # # # # # # # # # # #""".split("\n")
NAMES="Ada Ahmed Aline Amir Anna Anton Bianca Boris Chloe Cyril Dora Edgar Elsa Erik Eva Felix Fiona Gaspard Greta Hana Henri Igor Iris Ivan Jana Joel Kira Leon Lena Marc Mina Nils Nina Omar Pia Ravi Rita Simon Tara Uma".split()
def big(raw=RAW):
    d=copy.deepcopy(raw); d["orders_per_day"]*=2; d["new_orders"]["waiting_at_opening"]*=2
    d["map"]["squares"]=SQ; sign={v:k for k,v in d["map"]["signs"].items()}; used=" ".join(SQ).split()
    d["machines"]=[{"id":f"{s.lower()}-{n}","step":s} for s in d["steps"] for n in range(1,1+sum(x.startswith(sign[s]) and x[1:].isdigit() for x in used))]
    d["workers"]|={n:w for n,w in zip(NAMES,list(raw["workers"].values()),strict=True)}
    d["mechanics"]|={"Walter":{"shift":"Morning"},"Xenia":{"shift":"Evening"}}
    d["carts"]["number"]*=2
    for b in d["breakdowns"].values(): b["average_per_day"]*=2
    for k in d["money"]["each_day"]: d["money"]["each_day"][k]*=2
    return Factory.model_validate(d)
if __name__=="__main__":
    t=time.time(); b=big(); print(len(b.machines),len(b.workers), {s:sum(m.step==s for m in b.machines) for s in b.steps})
    Y=F.model_copy(update={"orders_can_be_refused":False}); B=b.model_copy(update={"orders_can_be_refused":False})
    R={**RULES,"closest":"closest-deadline"}
    for f,c in ((Y,(220,"shops",(.5,2))),(B,(440,"shops",(.5,2))),(B,(480,"shops",(.5,2)))): table(f,[c],range(2001,2021),R); print(round(time.time()-t),"s")
