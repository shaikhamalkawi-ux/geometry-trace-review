from contrast_replay import greed,clipped,vertex_oracle,inflation
import steel_pilot as sp
bs=[]
for i in range(4):
 l=2*i;h=l+2
 bs.append(sp.extrem([[(l,0)],[(x,y) for x in (l,h) for y in (-1,1)],[(h,0)]]))
lo,hi=zip(*bs);m1=[1,1,0,0];m2=[0,1,1,0];T=0
A=clipped(lo,hi,T,{0,1});B=clipped(lo,hi,T,{1,2});C=greed(lo,hi,[i-j for i,j in zip(m1,m2)],T)
assert bs==[(-2,2)]*4 and A==B==(-4,4) and C==(-4,4) and C==vertex_oracle(lo,hi,[1,0,-1,0],T) and inflation(lo,hi,T,m1,m2)[:2]==(4,4)
print('DISTINCT OVERLAPPING GEOMETRY WITNESS: PASS',bs,'marginals',A,B,'independent',(-8,8),'joint',C)
