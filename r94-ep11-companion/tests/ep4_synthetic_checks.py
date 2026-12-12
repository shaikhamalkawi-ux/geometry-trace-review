"""Second-pass, exact synthetic checks, independent of the archived geometry implementation."""
import itertools as it, random, json, hashlib, pathlib, re
from functools import lru_cache
R=random.Random(561497)
def det(a,b):return a[0]*b[1]-a[1]*b[0]
def dsum(p,closed=False):return sum(det(a,b) for a,b in zip(p,p[1:]))+(det(p[-1],p[0]) if closed else 0)
def rect(p):
 x,y=p; a,b,c,d=[R.randint(0,3) for _ in range(4)]; return tuple(sorted(set(it.product((x-a,x+b),(y-c,y+d)))))
def brute(regs,closed=False):
 vals=[dsum(q,closed) for q in it.product(*regs)];return min(vals),max(vals)
def dp(regs,closed=False):
 def go(start):
  state={v:(0,0) for v in (regs[0] if start is None else (start,))}
  for vs in regs[1:]: state={v:(min(a+det(u,v) for u,(a,b) in state.items()),max(b+det(u,v) for u,(a,b) in state.items())) for v in vs}
  return min(a+(det(v,start) if start is not None else 0) for v,(a,b) in state.items()),max(b+(det(v,start) if start is not None else 0) for v,(a,b) in state.items())
 vs=[go(v) for v in regs[0]] if closed else [go(None)]; return min(x for x,y in vs),max(y for x,y in vs)
counts={'P1_vertex_recurrence':0,'P2_reference_containment':0,'P3_inside_one_sided_clipping':0,'P4_pure_side_extrema':0,'P5_pattern_joint_feasibility':0,'P4_shorter_side_exact':0}
for _ in range(80):
 p=[(R.randint(-4,4),R.randint(-4,4)) for i in range(R.randint(2,5))];regs=[rect(v) for v in p]
 for c in [False,True]: assert brute(regs,c)==dp(regs,c);counts['P1_vertex_recurrence']+=1
# Each cut: disjoint unknown inside/outside with fixed query and block endpoints. In one-block
# cases the complement consists of two separate paths. In two-cut cases share an exact block knot.
def makecut(points,regions,pathsq,pathso):
 def scope(paths):
  unknown=sorted({i for path in paths for i in path[1:-1]}); result=[]
  for k in range(len(unknown)+1):
   for mask in it.combinations(unknown,k):
    lo=hi=0
    for path in paths:
     a,b=brute([((points[i],) if j in (0,len(path)-1) or i in mask else regions[i]) for j,i in enumerate(path)]);lo+=a;hi+=b
    result.append((k,lo,hi))
  q=sum(dsum([points[i] for i in path]) for path in paths)
  return result,q,len(unknown)
 Q,q,nq=scope(pathsq);O,o,no=scope(pathso);T=q+o
 allpairs=[]; patterns=[]
 for k,l,u in Q:
  assert l<=q<=u
  for h,a,b in O:
   L,U=max(l,T-b),min(u,T-a);assert L<=q<=U;counts['P2_reference_containment']+=1
   allpairs.append((k+h,q-L,U-q))
   # unchosen side not needed for same-side patterns; opposite sides use disjoint masks
   patterns.extend([(k,q-l,u-q),(h,b-o,o-a),(k+h,q-l,o-a),(k+h,b-o,u-q)])
 # P3 inside-only and direct interval extrema (outside left undisclosed)
 o0=next((a,b) for h,a,b in O if h==0)
 for budget in range(nq+no+1):
  arr=[(q-l,u-q) for k,l,u in Q if k<=budget];actual=[(q-max(l,T-o0[1]),min(u,T-o0[0])-q) for k,l,u in Q if k<=budget]
  assert min(a for a,b in actual)==min(min(a for a,b in arr),o0[1]-o)
  assert min(b for a,b in actual)==min(min(b for a,b in arr),o-o0[0]);counts['P3_inside_one_sided_clipping']+=2
  actual=[(a,b) for k,a,b in allpairs if k<=budget]
  lhs=min(a for a,b in actual),min(b for a,b in actual)
  Qr=[(q-l,u-q) for k,l,u in Q if k<=budget];Or=[(b-o,o-a) for k,a,b in O if k<=budget]
  assert lhs==(min([a for a,b in Qr+Or]),min([b for a,b in Qr+Or]));counts['P4_pure_side_extrema']+=2
 assert any(k<=min(nq,no) and a==b==0 for k,a,b in allpairs);counts['P4_shorter_side_exact']+=1
 return allpairs,patterns
for case in range(60):
 n=8 if case<30 else 13;p=[(R.randint(-6,6),R.randint(-6,6)) for i in range(n)];rs=[rect(v) for v in p]
 if case<30: cuts=[makecut(p,rs,[list(range(2,6))],[list(range(0,3)),list(range(5,8))])]
 else:cuts=[makecut(p,rs,[list(range(3,7))],[list(range(0,4))]),makecut(p,rs,[list(range(6,10))],[list(range(9,13))])]
 def combine(j):return [(sum(z[0] for z in rr),sum(z[1] for z in rr),sum(z[2] for z in rr)) for rr in it.product(*(a[j] for a in cuts))]
 A=combine(0);B=combine(1)
 for k in range(11):
  a=[(x,y) for b,x,y in A if b<=k];b=[(x,y) for h,x,y in B if h<=k];
  for x,y in a: assert any(u<=x and v<=y for u,v in b);counts['P5_pattern_joint_feasibility']+=1
  for x,y in b: assert any(u<=x and v<=y for u,v in a);counts['P5_pattern_joint_feasibility']+=1
print(json.dumps({"status":"PASS","synthetic_case_groups":60,"independent_chain_cases":80,"checks":counts,"scope":"Finite synthetic portion of EP4; private historical source identity checks excluded."},indent=2))
