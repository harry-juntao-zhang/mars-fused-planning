import numpy as np, pandas as pd, random, sys
from multiprocessing import Pool
sys.path.insert(0,'.')
from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs
from fused import run_belief
def job(prod):
    rb=Robot(); z=np.load(f'data/crops/{prod}.npz')['z'].astype(float); gt=Graph(z,CELL,rb)
    P,_=pairs(z,gt,5,random.Random(prod)); yy,xx=np.mgrid[0:z.shape[0],0:z.shape[1]]
    priors={'const+5m':z+5.0,'tilt5m_per_km':z+5.0*(xx*CELL)/1000,'E20':prior_dem(z,CELL,20)}
    out=[]
    for pi,(s,g) in enumerate(P[:1]):
        o=run(gt,gt,s,g,CELL,None)
        if o['energy_kJ']<133.5: continue
        for pn,zp in priors.items():
            gp=Graph(zp,CELL,rb)
            for b in ('mixed','fused'):
                x=run_belief(gt,gp,z,zp,s,g,CELL,20,1,rb,b)
                if x['success']: out.append(dict(prod=prod,pair=pi,prior=pn,belief=b,x=100*(x['energy_kJ']/o['energy_kJ']-1)))
    print(prod,flush=True); return out
if __name__=='__main__':
    crops=list(pd.read_csv('results/j3_crops.csv')['product'])[::10][:6]
    with Pool(2) as p: rows=sum(p.map(job,crops),[])
    r=pd.DataFrame(rows); r.to_csv('results/posthoc/offset_control_runs.csv',index=False)
    print(r.groupby(['prior','belief']).x.agg(['median','mean','count']).round(2))
