"""Exact implementation of R61's existing duration-weighted query arithmetic.
No source values enter a bound until an explicit disclosure. Integer time and
transformed coordinates share exact units, never binary64 accumulation.
"""
from bisect import bisect_left
from itertools import accumulate
from numbers import Integral, Rational

def pref(xs): return list(accumulate(xs,initial=0))
def times(t):
    if len(t)<2 or any(not isinstance(x,Integral) or isinstance(x,bool) for x in t):raise ValueError('need exact integer timestamps')
    t=tuple(map(int,t))
    if any(a>=b for a,b in zip(t,t[1:])):raise ValueError('timestamps not strictly increasing')
    return t

def window(w,n):
    a,b=w
    if not isinstance(a,Integral) or not isinstance(b,Integral) or not 0<=a<b<n:raise ValueError('invalid window')
    return int(a),int(b)

def value(kind,x,tau):
    if kind=='abs':return x
    if kind=='square':return x*x
    if kind=='exceedance':return int(x>tau)
    raise ValueError('unknown metric')

def exact_value(x):
    return isinstance(x,Rational) and not isinstance(x,bool)

def exact_prefix(t,x):
    t=times(t)
    if len(x)!=len(t)-1:raise ValueError('one value per left endpoint')
    if any(not exact_value(v) for v in x):raise ValueError('exact rational values required')
    return pref((b-a)*v for a,b,v in zip(t,t[1:],x))

def contrast(t,p,A,C):
    a,b=window(A,len(t)); c,d=window(C,len(t)); return (t[d]-t[c])*(p[b]-p[a])-(t[b]-t[a])*(p[d]-p[c])

class WeightedRanges:
    def __init__(self,t,B):
        self.t=times(t); self.n=len(t)
        if len(B)!=self.n-1:raise ValueError('one interval per left endpoint')
        if any(not exact_value(l) or not exact_value(u) for l,u in B):raise ValueError('exact rational bounds required')
        if any(l>u for l,u in B):raise ValueError('reversed bounds')
        self.B=tuple(B); self.dt=tuple(b-a for a,b in zip(self.t,self.t[1:]));self.L=pref(d*l for d,(l,u) in zip(self.dt,B));self.U=pref(d*u for d,(l,u) in zip(self.dt,B))
    def corrected(self,disclosed):
        ids=sorted(disclosed);dl=[];du=[]
        for i in ids:
            if not isinstance(i,Integral) or not 0<=i<self.n:raise ValueError('disclosure outside parent')
            # final row is stored if requested but has no left-endpoint contribution.
            if i==self.n-1: continue
            x=disclosed[i];l,u=self.B[i]
            if not exact_value(x):raise ValueError('exact rational disclosed value required')
            if not l<=x<=u:raise ValueError('disclosed value outside trusted interval')
            dl.append(self.dt[i]*(x-l));du.append(self.dt[i]*(x-u))
        return tuple(i for i in ids if i<self.n-1),pref(dl),pref(du)
    def get(self,a,b,D):
        ids,dl,du=D;i=bisect_left(ids,a);j=bisect_left(ids,b)
        return self.L[b]-self.L[a]+dl[j]-dl[i],self.U[b]-self.U[a]+du[j]-du[i]
    def calc(self,A,C,D=((),(0,),(0,)),ind=False):
        a,b=window(A,self.n);c,d=window(C,self.n);da=self.t[b]-self.t[a];db=self.t[d]-self.t[c]
        if ind:
            al,au=self.get(a,b,D);bl,bu=self.get(c,d,D);return db*al-da*bu,db*au-da*bl
        lo=hi=0;end=sorted({a,b,c,d})
        for i,j in zip(end,end[1:]):
            q=db*(a<=i<b)-da*(c<=i<d)
            if q:
                l,u=self.get(i,j,D);lo+=q*(l if q>0 else u);hi+=q*(u if q>0 else l)
        return lo,hi
