#!/usr/bin/env python3
"""Deterministic vector figures from frozen numerical ledgers and labelled schematics.
Requires Python, NumPy and Matplotlib. Run beside figure_data.json.
No generative-image model, source waveform synthesis or numerical refitting.
"""
import json
from fractions import Fraction as Q
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, FancyBboxPatch
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, LogLocator
from matplotlib import rcParams
P=Path(__file__).resolve().parent
D=json.loads((P/'figure_data.json').read_text())
rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':11,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'text.color':'#202d35','axes.labelcolor':'#202d35','xtick.color':'#202d35','ytick.color':'#202d35','savefig.facecolor':'white','mathtext.fontset':'dejavusans'})
blue='#2166ac'; teal='#007c78'; orange='#bf7315'; red='#a33c32'; gray='#617480'; light='#e9eff2'; ink='#202d35'; green='#dceee8'
def save(f,name):
    f.savefig(P/name,format='pdf',metadata={'Title':name.replace('.pdf',''),'Creator':'Deterministic Matplotlib script','CreationDate':datetime(2026,12,11,tzinfo=timezone.utc),'ModDate':datetime(2026,12,11,tzinfo=timezone.utc)});plt.close(f)
def title(ax,t):ax.set_title(t,loc='left',fontweight='bold',pad=8)
def blank(ax,x=(0,1),y=(0,1)):ax.set_xlim(*x);ax.set_ylim(*y);ax.axis('off')
def interval(ax,x1,x2,y,c,lw=3):
    ax.plot([x1,x2],[y,y],color=c,lw=lw,solid_capstyle='butt');ax.plot([x1,x2],[y,y],marker='|',ls='none',color=c,ms=9,mew=1.5)
# Figure 1: explicitly schematic. The geometry polygon is computed by clipping.
f,aa=plt.subplots(2,2,figsize=(7.05,4.85));f.subplots_adjust(left=.10,right=.98,top=.94,bottom=.08,wspace=.36,hspace=.58)
a,b,c,d=aa.flat
ex,ey,g=1,.8,.65
pts=[(-ex,-ey),(ex,-ey),(ex,ey),(-ex,ey)]
for v in (np.array([1.,-1.]),np.array([-1.,1.])):
    out=[]
    for s,e in zip(pts,pts[1:]+pts[:1]):
        s=np.asarray(s);e=np.asarray(e);fs=v@s-g;fe=v@e-g
        if fs<=0:out.append(tuple(s))
        if (fs<0<fe) or (fe<0<fs):out.append(tuple(s+(e-s)*(-fs)/(fe-fs)))
    pts=out
assert len(pts)==6 and all(abs(x-y)<=g+1e-12 for x,y in pts)
a.add_patch(Rectangle((-ex,-ey),2*ex,2*ey,fc='none',ec=gray,ls='--',lw=1.1));a.add_patch(Polygon(pts,closed=True,fc='#c9e7e1',ec=teal,lw=1.7));a.scatter(*np.array(pts).T,s=16,color=teal,zorder=4);a.axhline(0,color='#adb9c1',lw=.6);a.axvline(0,color='#adb9c1',lw=.6);a.plot(0,0,'o',ms=4,color=ink)
a.set(xlim=(-1.22,1.22),ylim=(-1,1),xticks=[-1,0,1],yticks=[-.8,0,.8],xlabel=r'Offset $u_p$',ylabel=r'Offset $u_q$');a.set_xticklabels([r'$-\epsilon_p$','0',r'$\epsilon_p$']);a.set_yticklabels([r'$-\epsilon_q$','0',r'$\epsilon_q$']);a.text(.025,.94,r'$|u_p-u_q|\leq\gamma$',transform=a.transAxes,va='top',fontsize=8.3,bbox=dict(fc='white',ec='none',pad=1.3));title(a,'(a) Admissible row region')
blank(b,(0,4),(0,2));title(b,'(b) At most two cut blocks')
for j in range(4):
    b.add_patch(Rectangle((j+.05,.72),.95,.62,fc=light,ec=gray,lw=.8));b.text(j+.52,1.16,rf'$T_{j+1}$',ha='center')
b.add_patch(Rectangle((.5,.72),3.05,.30,fc='#a9d9ce',ec='none'));b.plot([.05,1,2,3,4],[.72]*5,'o',color=ink,ms=4);b.plot([.5,3.55],[.72,.72],'o',color=orange,ms=6);b.text(.5,.59,'a',ha='center',color=orange);b.text(3.55,.59,'b',ha='center',color=orange);b.text(.52,1.48,'Cut 1',ha='center',color=teal);b.text(2,1.48,'Full blocks',ha='center');b.text(3.53,1.48,'Cut 2',ha='center',color=teal);b.annotate('',xy=(3.55,.30),xytext=(.5,.30),arrowprops=dict(arrowstyle='|-|',color=teal,lw=1.2));b.text(2,.12,'Query [a,b]; endpoints exact',ha='center',fontsize=9)
blank(c,(0,10),(0,3.3));title(c,'(c) Intersect attainable intervals')
interval(c,.7,6.5,2.55,blue);c.text(3.6,2.76,r'$[l_j,u_j]$',ha='center');interval(c,3.1,9,1.58,orange);c.text(6.05,1.80,r'$[T_j-u_j^o,T_j-l_j^o]$',ha='center');interval(c,3.1,6.5,.65,teal);c.text(4.8,.89,r'$B_j$ = intersection',ha='center');c.text(4.8,.09,r'$J_{ab}\in C+\sum_{j\in\mathcal{C}_{ab}} B_j$',ha='center',fontsize=9)
blank(d,(0,10),(0,3.4));title(d,'(d) Verdict for fixed held value')
d.add_patch(Rectangle((4,.35),2.9,2.48,fc=green,ec='none'));d.text(5.45,2.97,r'Acceptance set $A_r$',ha='center',fontsize=9);interval(d,4.4,6.45,2.4,teal);interval(d,.8,3.25,1.5,red);interval(d,2.9,5.1,.62,orange);d.text(7.22,2.4,'PASS',va='center',weight='bold',color=teal,fontsize=9);d.text(7.22,1.5,'FAIL',va='center',weight='bold',color=red,fontsize=9);d.text(7.22,.62,'UNRESOLVED',va='center',weight='bold',color=orange,fontsize=8.5)
save(f,'fig01_conditional_geometry.pdf')
# Figure 2: separate disclosure from the conditional-interval schematic. Counts here are illustrative.
f,aa=plt.subplots(1,2,figsize=(7.05,2.75));f.subplots_adjust(left=.03,right=.99,top=.89,bottom=.05,wspace=.20)
a,b=aa;blank(a,(-.2,8.2),(0,3.1));title(a,'(a) Complete the shorter side')
a.add_patch(Rectangle((0,1.33),3,0.65,fc='#f7e8d1',ec='none'));a.add_patch(Rectangle((3,1.33),5,0.65,fc='#dceee8',ec='none'))
a.plot([0,8],[1.66,1.66],color=gray,lw=1);a.plot([0,3,8],[1.66]*3,'o',color=ink,ms=5);a.scatter([1,2],[1.66]*2,facecolor=orange,edgecolor=ink,s=32,zorder=4);a.scatter([3.83,4.67,5.5,6.33,7.17],[1.66]*5,facecolor='white',edgecolor=teal,s=26,zorder=4)
a.text(1.5,2.16,r'Outside $O$: 2 rows',ha='center',fontsize=9);a.text(5.5,2.16,r'Inside $Q$: 5 rows',ha='center',fontsize=9);a.text(0,1.05,'Block end',ha='left',fontsize=8);a.text(3,1.05,'Query end',ha='center',fontsize=8);a.text(8,1.05,'Block end',ha='right',fontsize=8)
a.text(4,.62,r'Trusted $T=Q+O$; reveal 2 outside rows',ha='center',fontsize=9);a.text(4,.21,r'Then $Q=T-O$ is exact',ha='center',color=teal,weight='bold');a.text(4,2.65,'Illustrative unknown-row counts',ha='center',fontsize=8.5,color=gray)
blank(b,(0,10),(0,3.1));title(b,'(b) Common-set endpoint patterns')
b.text(5.9,2.76,'Upper-endpoint source',ha='center',fontsize=9);b.text(3.7,2.41,'Q',ha='center',weight='bold');b.text(7.5,2.41,'O',ha='center',weight='bold');b.text(.15,1.55,'Lower source',rotation=90,ha='center',va='center',fontsize=8.5)
for row,ls in enumerate(['Q','O']):
    y=1.65-row*.86;b.text(1.00,y+.34,ls,ha='center',va='center',weight='bold')
    for col,us in enumerate(['Q','O']):
        x=1.85+col*3.8; same=ls==us; b.add_patch(Rectangle((x,y),3.55,.70,fc=light if same else '#dceee8',ec=gray,lw=.7));b.text(x+1.775,y+.48,ls+us,ha='center',va='center',weight='bold',fontsize=10);b.text(x+1.775,y+.18,'joint row set' if same else 'disjoint sides',ha='center',va='center',fontsize=8.5)
b.text(5.35,.22,'Allocate a single total row budget across cuts.',ha='center',fontsize=8.5)
save(f,'fig02_selective_disclosure.pdf')
# Figure 3: exact normalized reference intervals. All three held values positive.
f,a=plt.subplots(figsize=(7.05,2.65));f.subplots_adjust(left=.24,right=.97,top=.90,bottom=.36)
low,high=float(Q(20,21)),float(Q(20,19));a.axvspan(low,high,color=green,zorder=0);a.axvline(1,ls='--',color=gray,lw=.9)
colors={'P':teal,'F':red,'U':orange}
for i,r in enumerate(D['examples']):
    y=2-i; v={k:float(Q(x)) for k,x in r['ratios'].items()}; interval(a,v['lower'],v['upper'],y,colors[r['initial']],2.2);a.plot(v['reference'],y,marker='D',mec=ink,mfc='white',ms=5,zorder=5);a.text(1.064,y,{'P':'PASS','F':'FAIL','U':'UNRESOLVED'}[r['initial']],va='center',fontsize=9,weight='bold',color=colors[r['initial']])
a.set(yticks=[2,1,0],yticklabels=[f"[{r['a']}, {r['b']}]" for r in D['examples']],xlim=(.855,1.16),ylim=(-.48,2.47),xlabel='Reference / fixed held integral (dimensionless)',ylabel='Query window');a.set_xticks([.87,.90,.95,1,1.05,1.1,1.15]);a.grid(axis='x',alpha=.18);a.legend(handles=[Line2D([0],[0],color=ink,marker='D',mfc='white',ls='none',label='Exact reference'),Line2D([0],[0],ls='--',color=gray,label='Held value'),Rectangle((0,0),1,1,fc=green,label='Acceptance set')],loc='upper center',bbox_to_anchor=(.5,-.43),ncol=3,frameon=False,fontsize=8.3)
save(f,'fig03_real_verdict_intervals.pdf')
# Figure 4: byte ratios, not network rate. Different comparator contracts are explicit.
f,(a,b)=plt.subplots(1,2,figsize=(7.05,3.5),gridspec_kw={'width_ratios':[1.15,1]});f.subplots_adjust(left=.19,right=.97,top=.84,bottom=.21,wspace=.53)
labels=['UCSD','UPC','EPFL','ETH time','ETH processed']
for i,r in enumerate(D['wire']):
    c=r['certificate_cold_zlib']/r['direct_cold_zlib'];w=r['certificate_warm_zlib']/r['direct_warm_zlib'];a.plot([w,c],[i,i],color='#b9c2c8',lw=1);a.plot(c,i,'s',color=orange,ms=6);a.plot(w,i,'o',color=teal,ms=6)
a.set(xscale='log',xlim=(.002,5.5),yticks=range(5),yticklabels=labels,ylim=(4.5,-.5),xlabel='Certificate / direct bytes');a.axvline(1,ls='--',color=ink,lw=1);a.grid(axis='x',which='major',alpha=.2);title(a,'(a) Separate batch costs');a.set_xticks([.01,.1,1]);a.set_xticklabels(['0.01','0.1','1'])
for i,r in enumerate(D['repeat'],start=1):
    c=r['cold']['certificate']/r['cold']['direct'];w=r['common_archive']['certificate']/r['common_archive']['direct'];b.plot([w,c],[i,i],color='#c3cbd0',lw=.8);b.plot(c,i,'s',color=orange,ms=4.5);b.plot(w,i,'o',color=teal,ms=4.5)
b.set(xscale='log',xlim=(.002,5.5),ylim=(18.7,.3),yticks=[1,6,12,18],xlabel='Certificate / direct bytes',ylabel='UCSD trace (sorted ID)');b.axvline(1,ls='--',color=ink,lw=1);b.grid(axis='x',which='major',alpha=.2);title(b,'(b) Repeated traces');b.set_xticks([.01,.1,1]);b.set_xticklabels(['0.01','0.1','1'])
f.legend(handles=[Line2D([],[],marker='s',ls='none',color=orange,label='Cold start'),Line2D([],[],marker='o',ls='none',color=teal,label='Shared archive'),Line2D([],[],ls='--',color=ink,label='Equal bytes')],loc='lower center',bbox_to_anchor=(.54,.005),ncol=3,frameon=False,fontsize=9)
save(f,'fig04_payload_boundary.pdf')
# Figure 5: both measured passes; do not use historical R89 timings as same-pass baseline.
f,(a,b)=plt.subplots(1,2,figsize=(7.05,3.25),gridspec_kw={'width_ratios':[1,1.18]});f.subplots_adjust(left=.12,right=.97,top=.84,bottom=.23,wspace=.52)
styles={1:('o',blue),2:('s',orange)}
for j,k in enumerate(['R88_cpu_ns','R90_cold_cpu_ns','R90_persistent_cpu_ns']):
    rr=[r for r in D['cpu'] if r['group']=='all']; v=[r[k]/1e9 for r in rr];a.plot([j,j],v,color='#a9b6be',lw=1.2)
    for r,y in zip(rr,v):m,col=styles[r['pass_id']];a.plot(j,y,marker=m,color=col,ms=6,ls='none')
a.set(xticks=range(3),xticklabels=['Guarded','No reuse','Reuse'],ylim=(0,12.5),ylabel='Summed receiver CPU (s)');a.grid(axis='y',alpha=.2);title(a,'(a) All 84 batches');a.tick_params(axis='x',labelsize=8.5)
groups=['all','multi_batch','actual_hit','miss']; lab=['All (84)','Multi-batch (36)','Hit only (18)','Miss only (66)']
for i,g in enumerate(groups):
    rr=[r for r in D['cpu'] if r['group']==g];vs=[float(Q(r['saving_pct'])) for r in rr];b.plot(vs,[i,i],color='#a9b6be',lw=1.1)
    for r,x in zip(rr,vs):m,col=styles[r['pass_id']];b.plot(x,i,marker=m,color=col,ms=5.5,ls='none')
b.axvline(0,color=ink,lw=.9,ls='--');b.set(xlim=(-13,105),ylim=(3.5,-.5),yticks=range(4),yticklabels=lab,xlabel='CPU reduction vs no reuse (%)');b.set_xticks([0,25,50,75,100]);b.grid(axis='x',alpha=.2);title(b,'(b) Reuse effect by subset')
f.legend(handles=[Line2D([],[],marker=m,color=col,ls='none',label=f'Pass {p}') for p,(m,col) in styles.items()],loc='lower center',bbox_to_anchor=(.5,.01),ncol=2,frameon=False)
save(f,'fig05_receiver_cost.pdf')
# Figure S1: schematic indices, then exact signed error-change magnitudes. The 2 exact ties are explicitly excluded from the log axis.
f,(a,b)=plt.subplots(1,2,figsize=(7.05,3.00),gridspec_kw={'width_ratios':[1.05,1]});f.subplots_adjust(left=.07,right=.98,top=.85,bottom=.22,wspace=.36)
blank(a,(-.7,12.7),(0,3));title(a,'(a) Match only the common grid');xs=np.arange(13);a.hlines([1.92,.86],0,12,color=gray,lw=.8);a.scatter(xs,[1.92]*13,s=20,fc='white',ec=gray,zorder=3);a.scatter(xs[::4],[1.92]*4,s=32,fc=teal,ec=ink,zorder=4);a.scatter(xs[::4],[.86]*4,s=32,marker='s',fc=blue,ec=ink,zorder=4)
for x in xs[::4]:a.plot([x,x],[.94,1.84],ls=':',color=teal,lw=1);a.text(x,.60,f'{x//4}',ha='center',fontsize=8)
a.text(0,2.28,'Table position: near 4 kHz',fontsize=9);a.text(0,1.18,'Nut-force sum: near 1 kHz',fontsize=9);a.text(6,.20,r'$t_F[i]=t_x[4i]$ (exact match)',ha='center',fontsize=9);a.text(6,2.74,'Index schematic, not elapsed time',ha='center',color=gray,fontsize=8)
for key,col,ls in [('improved',teal,'-'),('worsened',orange,'--')]:
    vv=sorted(abs(float(Q(r['delta_pp']))) for r in D['paired'] if r['comparison']==key);assert len(vv)==129 and vv[0]>0;b.step(vv,np.arange(1,len(vv)+1)/len(vv)*100,where='post',color=col,ls=ls,lw=1.6,label=f'{key.capitalize()} (129)')
b.set(xscale='log',ylim=(0,103),xlabel='Magnitude of error change\n(percentage points)',ylabel='Within sign group (%)');b.set_xlim(1e-19,4e-7);b.set_xticks([1e-18,1e-15,1e-12,1e-9,1e-7]);b.grid(axis='x',alpha=.18);b.legend(loc='lower right',frameon=False,fontsize=8);title(b,'(b) Paired error changes');b.text(.02,.94,'Two exact ties omitted',transform=b.transAxes,va='top',fontsize=8,color=gray)
save(f,'figS01_common_grid.pdf')
print('Generated six vector PDFs from fixed figure data; Matplotlib',matplotlib.__version__)
