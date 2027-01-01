"""Extra weight and uncertainty tests. Changes nothing in the release. Reads city_scores.csv. Needs numpy 2.5.3.
  python sensitivity_extended.py           writes sensitivity_extended_results.txt
  python sensitivity_extended.py --check   runs the tests again and fails unless the saved file matches byte for byte
Same bytes on every computer: numbers are rounded before they are printed, scores are rounded to 9 places before they are
ranked, ties keep the order of city_scores.csv, and places that never came first are not listed as first.
Ranks here split ties, so they can differ by a place or so from the release ranks, where equal scores share a rank."""
import csv, io, os, sys, numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
if np.__version__ != "2.5.3": print("Note: these results were made with numpy 2.5.3. This is", np.__version__, file=sys.stderr)
OUT=io.StringIO()
def clean(x):
    if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return type(x)(clean(v) for v in x)
    if isinstance(x,(float,np.floating)): return round(float(x),3)+0.0
    return int(x) if isinstance(x,np.integer) else x
def say(*a,end='\n'): OUT.write(' '.join(str(clean(x)) for x in a)+end)
R=[r for r in csv.DictReader(open('city_scores.csv',encoding='utf-8')) if r['ranked']=='yes']
Z=dict(income=(20000,100000),poverty=(40,5),employment=(40,85),homeowners=(10,80),bachelors=(5,50),uninsured=(30,0));K=list(Z)
W0=np.array([1/9,1/9,1/9,1/6,1/6,1/3]);rk=lambda s:(-np.round(s,9)).argsort(-1,kind='stable').argsort(-1,kind='stable')+1
def pts(v,z=Z): return np.stack([np.clip(100*(v[...,i]-z[k][0])/(z[k][1]-z[k][0]),0,100) for i,k in enumerate(K)],-1)
cor=lambda a,b:np.corrcoef(a,b)[0,1];Q=lambda a,*p:[round(float(x),1) for x in np.quantile(a,p)]
for c in('city','metro','micro'):
    G=[r for r in R if r['cohort']==c];n=len(G);V=np.array([[float(r[k]) for k in K] for r in G]);M=np.array([[float(r[k+'_margin']) for k in K] for r in G]);P=pts(V);s=P@W0;r0=rk(s);nm=[r['name'] for r in G]
    assert all(abs(x-float(r['six_measure_score']))<.06 for x,r in zip(s,G))
    show=[i for i,x in enumerate(nm) if 'Wisconsin' in x or ' WI ' in x]
    say('\n==',c,n);say('correlation of each measure points with score',dict(zip(K,[round(cor(P[:,i],s),2) for i in range(6)])),'| insurance with mean of other five',round(cor(P[:,5],P[:,:5].mean(1)),2));say('spread (SD) of points',dict(zip(K,P.std(0).round(1))))
    C=(P-P.mean(0))*W0;say('share of score variance by measure',dict(zip(K,[round(float((C[:,i]*(s-s.mean())).mean()/s.var()),2) for i in range(6)])))
    alts={'equal six':np.ones(6)/6,'insurance half weight':np.array([5/36]*3+[5/24]*2+[1/6]),'no insurance':np.array([1/6]*3+[1/4]*2+[0])}
    for i,k in enumerate(K):
        w=W0.copy();w[i]=0;
        if k!='uninsured': j=[0,1,2] if i<3 else [3,4];w[[x for x in j if x!=i]]=(1/3)/(len(j)-1)
        if k!='uninsured': alts['drop '+k]=w
    for a,w in alts.items():
        r=rk(P@w);m=abs(r-r0);say(f'{a:22} rank corr {cor(r,r0):.3f} median move {np.median(m):.0f} 90th pct {np.quantile(m,.9):.0f} max {m.max()} top10 kept {((r<=10)&(r0<=10)).sum()} bottom10 kept {((r>n-10)&(r0>n-10)).sum()}',{nm[i].split(',')[0]:(int(r0[i]),int(r[i])) for i in show} if a in('equal six','no insurance') else '')
    g=np.random.default_rng(20261231)
    part=g.dirichlet(np.ones(3)*1,5000)*.6+.4/3  # every part between 13% and 73%
    w=np.c_[np.repeat(part[:,:1]/3,3,1),np.repeat(part[:,1:2]/2,2,1),part[:,2:]];rr=rk(w@P.T);lo,hi=np.quantile(rr,[.05,.95],0);say('random part weights 13-73%: median width of 90% rank range',np.median(hi-lo),'first place share',{nm[i]:round(float((rr[:,i]==1).mean()),2) for i in np.argsort(-(rr==1).mean(0),kind='stable')[:3] if (rr[:,i]==1).any()},{nm[i].split(',')[0]:(int(lo[i]),int(hi[i])) for i in show})
    # survey error: independent vs correlated draws
    def sim(rho,N=4000):
        e=g.standard_normal((N,n,6));f=g.standard_normal((N,n,1));sg=np.array([1,-1,1,1,1,-1]);return pts(V+(np.sqrt(1-rho)*e+np.sqrt(rho)*f*sg)*M/1.645)@W0
    for rho in(0,.3):
        x=sim(rho);r=rk(x);a,b=np.quantile(r,[.05,.95],0);sd=x.std(0);say('draw correlation',rho,'median rank width',np.median(b-a),'middle third',np.median((b-a)[(r0>n/3)&(r0<=2*n/3)]),'| score SD typical',round(float(np.median(sd)),2),'reliability',round(float(1-(sd**2).mean()/s.var()),3))
        if rho==0:
            d=abs(s[:,None]-s[None]);z=d/np.sqrt(sd[:,None]**2+sd[None]**2);iu=np.triu_indices(n,1);say('pairs of places whose scores differ beyond survey error (90%)',round(float((z[iu]>1.645).mean()),2));o=np.argsort(r0,kind='stable');adj=z[o[:-1],o[1:]];say('neighbors in the list that differ',int((adj>1.645).sum()),'of',n-1)
    # combined
    idx=g.integers(0,5000,4000);x=pts(V+g.standard_normal((4000,n,6))*M/1.645);r=rk(np.einsum('nij,nj->ni',x,w[idx]));a,b=np.quantile(r,[.05,.95],0);say('survey error + weights together: median width',np.median(b-a),{nm[i].split(',')[0]:(int(a[i]),int(b[i])) for i in show})
    # marks +-20% of scale
    mv=[]
    for _ in range(1000):
        z={k:(a+g.uniform(-.2,.2)*(b-a),b+g.uniform(-.2,.2)*(b-a)) for k,(a,b) in Z.items()};mv.append(np.median(abs(rk(pts(V,z)@W0)-r0)))
    say('scoring marks moved up to 20%: median rank move',Q(mv,.5,.95))
    pe=1.5/1.645;say('first differences: unadjusted income rank corr',end=' ');U=V.copy();U[:,0]=[float(r['income_unadjusted']) for r in G];r=rk(pts(U)@W0);say(round(cor(r,r0),3),'median move',np.median(abs(r-r0)),'max',abs(r-r0).max())
new=OUT.getvalue().encode('utf-8')
if '--check' in sys.argv:
    same=new==open('sensitivity_extended_results.txt','rb').read(); print('sensitivity_extended_results.txt:', 'identical, byte for byte' if same else 'DIFFERENT'); sys.exit(not same)
open('sensitivity_extended_results.txt','wb').write(new); print('wrote sensitivity_extended_results.txt')
