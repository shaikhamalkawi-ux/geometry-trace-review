"""R82 UPC/Salerno limited ordered-record replay; exact OOXML decimal literals."""
import argparse,hashlib,zipfile,xml.etree.ElementTree as ET,json,collections
from pathlib import Path
from ucsd_replay import scaled,compute,csvout

def main():
 p=argparse.ArgumentParser();p.add_argument('workbook',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 sha=hashlib.sha256(a.workbook.read_bytes()).hexdigest();assert sha=='26065e56a3923add82c988876037fa5e50991eecc5c2e8c2ad636b3e2b430673';z=zipfile.ZipFile(a.workbook);assert z.testzip() is None
 ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};s=ET.fromstring(z.read('xl/sharedStrings.xml'));ss=[''.join(t.text or '' for t in x.findall('.//m:t',ns)) for x in s];w=ET.fromstring(z.read('xl/workbook.xml'));assert [x.attrib['name'] for x in w.findall('m:sheets/m:sheet',ns)]==['INFO','S1_L1'];root=ET.fromstring(z.read('xl/worksheets/sheet2.xml'));assert root.find('m:dimension',ns).attrib['ref']=='B2:C125160';rows=root.findall('m:sheetData/m:row',ns);assert [int(r.attrib['r']) for r in rows]==list(range(2,125161));
 def strings(row):return [ss[int(c.find('m:v',ns).text)] for c in row.findall('m:c',ns)]
 assert strings(rows[0])==['Displacement','Force'] and strings(rows[1])==['[mm]','(kN)'];v=[]
 for i,row in enumerate(rows[2:],4):
  cells=row.findall('m:c',ns);assert [c.attrib['r'] for c in cells]==['B'+str(i),'C'+str(i)];assert all(c.attrib.get('t','n')=='n' and c.find('m:f',ns) is None for c in cells);v.append([c.find('m:v',ns).text for c in cells]);
 x,xd=scaled([r[0] for r in v]);y,yd=scaled([r[1] for r in v]);X=list(zip(x,y));K,E,q,b,c,pc,ec=compute(X,[0]*len(X));assert len(q)==10 and all(r['kind']=='fixed' for r in q)
 csvout(a.out/'upc_query_ledger.csv',q);csvout(a.out/'upc_batch_costs.csv',b)
 d=dict(source_sha256=sha,specimen='S1-L1',status='KEEP_LIMITED_RECORDED_COORDINATES',rows=len(X),knots=len(K),x_scale=xd,y_scale=yd,cap_x=E[0],cap_y=E[1],x_zero=x.count(0),y_zero=y.count(0),repeat_x=sum(a==b for a,b in zip(x,x[1:])),time='not present',ramps='not present',queries=len(q),truth=dict(collections.Counter(r['truth'] for r in q)),bare=dict(collections.Counter(r['bare'] for r in q)),conditioned=dict(collections.Counter(r['conditioned'] for r in q)),shared=dict(collections.Counter(r['shared'] for r in q)),false_decisions=sum(r['conditioned'] not in ('U',r['truth']) or r['shared'] not in ('U',r['truth']) for r in q),dp_matches=c,plan_checks=pc,completion_checks=ec,direct_missing_rows=sum(r['direct_missing_rows'] for r in q),inside_rows=sum(r['inside_rows'] for r in q),shorter_rows=sum(r['shorter_rows'] for r in q));(a.out/'upc_summary.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
if __name__=='__main__':main()
