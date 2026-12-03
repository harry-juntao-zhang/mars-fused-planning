import glob, math, random, time, json
import numpy as np
from sim import Robot, Graph, prior_dem, run, plan, extract
CELL=4.0; r=Robot()
PRIORS=[None,8,20,40,100,200]; SENSE=[20,60]
def pairs(z, gt, n, rng):
    gy,gx=np.gradient(z,CELL); sl=np.degrees(np.arctan(np.hypot(gx,gy)))
    ys,xs=np.nonzero(sl[3:-3,3:-3]<10); ys+=3; xs+=3
    out=[]; tries=0
    while len(out)<n and tries<500:
        tries+=1; i,j=rng.randrange(len(ys)),rng.randrange(len(ys))
        d=CELL*math.hypot(ys[i]-ys[j],xs[i]-xs[j])
        if not 400<=d<=800: continue
        s,g=(int(ys[i]),int(xs[i])),(int(ys[j]),int(xs[j]))
        pred,_=plan(gt,gt,None,g)
        if extract(pred,s,g,gt.W) is None: continue
        out.append((s,g))
    return out, tries
res=[]
for f in sorted(glob.glob("data/pilot_crops/*.npz")):
    d=np.load(f); z=d["z"].astype(float); prod=str(d["product"])
    gy,gx=np.gradient(z,CELL); sl=np.degrees(np.arctan(np.hypot(gx,gy)))
    print(prod, "relief %.0f m, slope median %.1f p90 %.1f, >20deg %.1f%%"%(z.max()-z.min(),np.median(sl),np.percentile(sl,90),100*(sl>20).mean()))
    gt=Graph(z,CELL,r); rng=random.Random(prod)
    P,tries=pairs(z,gt,3,rng); print("  pairs",len(P),"tries",tries)
    graphs={pc:Graph(prior_dem(z,CELL,pc),CELL,r) for pc in PRIORS}
    for s,g in P:
        o=run(gt,gt,s,g,CELL,None); row={"prod":prod,"oracle":o}
        for pc in PRIORS:
            for R in SENSE:
                t=time.time(); x=run(gt,graphs[pc],s,g,CELL,R); x["sec"]=round(time.time()-t,2)
                row[f"{pc}_{R}"]=x
        res.append(row)
        print("  ", {k:(round(v["dist_m"]/o["dist_m"],2), round(v["energy_kJ"]/o["energy_kJ"],2), v["replans"], v.get("sec")) for k,v in row.items() if k not in ("prod","oracle")})
json.dump(res,open("data/pilot_results.json","w"),default=float)
