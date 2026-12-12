"""R82-DEV1. Only the published table-order representation is admitted; no native claims.
Usage: python epfl_audit_replay.py <source directory> <acquisition manifest> <output directory>.
"""
from pathlib import Path
import argparse,csv,hashlib,json,zipfile,xml.etree.ElementTree as ET,re,collections,posixpath
from decimal import Decimal
from ucsd_replay import scaled,compute,csvout
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
# Table 1, https://doi.org/10.3389/fbuil.2021.691553. Not inferred from curves.
TABLE={
 'Aribert and Lachal_2000.xlsx':['Group 3'],
 'Ciutina and Stratan_2008.xlsx':['PT-16/I-C','PT-22-C'],
 'Civjan and Singh_2003.xlsx':['S2C','S4C','S5C','S6C','S10C'],
 'Fan and Liu_2014.xlsx':['C2'],
 'Hawkins and Mitchell_1984.xlsx':['1R','3R','5R','7R'],
 'Nakajima et al_2003.xlsx':['B (Alt.)'],
 'Sun et al_2019.xlsx':['C3','C5'],
 'Suzuki and Kimura_2019.xlsx':[f'No. {i}' for i in range(1,14)],
 'Zandonini and Bursi_2000.xlsx':['NPC-01','NPC-02','NPC-04','NPC-05','RPC-01','RPC-02','RPC-03','RPC-04','RPC-05'],
 'Zhai et al_2018.xlsx':['P-S-13-C','P-S-16-C','P-S-19-C'],
 'Saari et al_2004.xlsx':['4'],
}
assert sum(map(len,TABLE.values()))==42

def read_sheets(path):
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  if 'xl/sharedStrings.xml' in z.namelist():
   ss=[''.join(t.text or '' for t in x.findall('.//m:t',NS)) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
  else:ss=[]
  book=ET.fromstring(z.read('xl/workbook.xml'))
  rel={x.attrib['Id']:x.attrib['Target'] for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
  for sheet in book.findall('m:sheets/m:sheet',NS):
   target=rel[sheet.attrib[REL]];target=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl',target))
   xml=z.read(target);root=ET.fromstring(xml);rows={};formulas=[];types={}
   for row in root.findall('m:sheetData/m:row',NS):
    rn=int(row.attrib['r']);d={}
    for c in row.findall('m:c',NS):
     addr=c.attrib['r'];col=re.match(r'[A-Z]+',addr).group();v=c.find('m:v',NS);typ=c.attrib.get('t','n');val=None
     if c.find('m:f',NS) is not None:formulas.append(addr)
     if v is not None and v.text is not None:val=ss[int(v.text)] if typ=='s' else v.text
     elif typ=='inlineStr':val=''.join(t.text or '' for t in c.findall('.//m:t',NS))
     if val is not None and val!='':d[col]=val;types[addr]=typ
    if d:rows[rn]=d
   yield sheet.attrib['name'],target,hashlib.sha256(xml).hexdigest(),rows,types,formulas

def main():
 a=argparse.ArgumentParser();a.add_argument('src',type=Path);a.add_argument('manifest',type=Path);a.add_argument('out',type=Path);a=a.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 m=[r for r in json.loads(a.manifest.read_text()) if r['record_id']==4660271];assert len(m)==12
 records=[];source=[];qall=[];ball=[];checks=collections.Counter();missing=[]
 for r in m:
  fn=r['filename'];p=a.src/fn
  if r['status']!='PASS_DOWNLOADED' and not r['status'].startswith('PASS_'):
   assert fn=='Saari et al_2004.xlsx';missing.append(fn);continue
  raw=p.read_bytes();assert len(raw)==r['bytes'] and hashlib.md5(raw).hexdigest()==r['expected_md5'] and hashlib.sha256(raw).hexdigest()==r['sha256']
  with zipfile.ZipFile(p) as z:assert z.testzip() is None
  source.append(dict(file=fn,bytes=len(raw),md5=r['expected_md5'],sha256=r['sha256'],crc='PASS',role='metadata only' if fn=='Dataset.xlsx' else 'published coordinate tables'))
  if fn=='Dataset.xlsx':
   ms=list(read_sheets(p));assert [x[0] for x in ms]==['Dataset','References'];assert [ms[0][3][i]['B'] for i in range(4,46)]==[k for k in ['1R','3R','5R','7R','NPC-01','NPC-02','NPC-04','NPC-05','RPC-01','RPC-02','RPC-03','RPC-04','RPC-05','S2C','S4C','S5C','S6C','S10C','Group 3',*[f'No. {i}' for i in range(1,14)],'B (Alt.)','PT-16/I-C','PT-22-C','P-S-13-C','P-S-16-C','P-S-19-C','C2','C3','C5','4']];continue
  for sheet,target,digest,rows,types,formula in read_sheets(p):
   key=sheet.rstrip();data={i:d for i,d in rows.items() if i>1};pairs=[i for i,d in data.items() if 'A' in d and 'B' in d];unpaired=[i for i,d in data.items() if ('A' in d)!=('B' in d)];extras=[f'{k}{i}' for i,d in data.items() for k in d if k not in ('A','B')];reasons=[]
   if key not in TABLE[fn]:reasons.append('specimen_id_not_exactly_matched')
   if rows.get(1)!={'A':'Slip [mm]','B':'Shear [kN]'}:reasons.append('header_mismatch')
   if pairs!=list(range(2,len(pairs)+2)) or unpaired:reasons.append('noncontiguous_or_incomplete_pairs')
   if extras:reasons.append('auxiliary_populated_cells')
   if formula:reasons.append('formula_present')
   if len(pairs)<41:reasons.append('fewer_than_41_rows')
   if any(types[k+str(i)]!='n' or not Decimal(data[i][k]).is_finite() for i in pairs for k in ('A','B')):reasons.append('nonliteral_or_nonfinite')
   rec=dict(file=fn,sheet=sheet,xml=target,xml_sha256=digest,table1_id=key if key in TABLE[fn] else '',pairs=len(pairs),unpaired_rows=';'.join(map(str,unpaired)),extra_cells=';'.join(extras),native_status='HOLD_NATIVE_LINEAGE',table_status='HOLD' if reasons else 'KEEP_LIMITED_TABLE_ORDER_ONLY',reasons=';'.join(reasons),x_scale='',y_scale='',knots='',cap_x='',cap_y='',queries='')
   if not reasons:
    x,xd=scaled([data[i]['A'] for i in pairs]);y,yd=scaled([data[i]['B'] for i in pairs]);X=list(zip(x,y));K,E,q,b,c,pc,ec=compute(X,[0]*len(X));assert len(q)==10
    rec.update(x_scale=xd,y_scale=yd,knots=len(K),cap_x=E[0],cap_y=E[1],queries=len(q));qall.extend(dict(file=fn,sheet=sheet,**row) for row in q);ball.extend(dict(file=fn,sheet=sheet,**row) for row in b);checks.update(dp_matches=c,plan_checks=pc,completion_checks=ec)
   records.append(rec)
 assert len(records)==41 and len(source)==11 and missing==['Saari et al_2004.xlsx']
 csvout(a.out/'source_lock.csv',source);csvout(a.out/'sheet_admission.csv',records);csvout(a.out/'query_ledger.csv',qall);csvout(a.out/'batch_costs.csv',ball)
 n=len(qall);admitted=[r for r in records if r['table_status'].startswith('KEEP')];count=lambda k:dict(collections.Counter(r[k] for r in qall));summary=dict(source_files=len(source),missing=missing,published_table1_specimens=42,actual_curve_sheets=len(records),all_paired_rows=sum(r['pairs'] for r in records),admitted_sheets=len(admitted),admitted_rows=sum(r['pairs'] for r in admitted),knots=sum(r['knots'] for r in admitted),held_sheets=len(records)-len(admitted),native_admitted=0,queries=n,truth=count('truth'),bare=count('bare'),conditioned=count('conditioned'),shared=count('shared'),false_determinate=sum(r['conditioned'] not in (r['truth'],'U') or r['shared'] not in (r['truth'],'U') for r in qall),zero_reference=sum(r['reference']==0 for r in qall),sign_changes=sum(r['reference']*r['held']<0 for r in qall),**checks,batches={})
 for obj in ('D','X','D_shared'):
  b=[r for r in ball if r['objective']==obj];summary['batches'][obj]=dict(batches=len(b),shorter_cold_wins=sum(r['shorter_cold_bytes']<r['direct_cold_bytes'] for r in b),shorter_cold_wins_plus24=sum(r['shorter_cold_bytes']+24<r['direct_cold_bytes'] for r in b),shorter_warm_wins=sum(r['shorter_warm_bytes']<r['direct_warm_bytes'] for r in b),joint_row_wins=sum(r['row_rows']<r['shorter_rows'] for r in b),scalar_cheaper_than_shorter_cold=sum(r['trusted_scalar_bytes']<r['shorter_cold_bytes'] for r in b),**{k:sum(r[k] for r in b) for k in ('direct_rows','direct_missing_rows','inside_rows','shorter_rows','row_rows','direct_cold_bytes','direct_warm_bytes','shorter_cold_bytes','shorter_warm_bytes','trusted_scalar_bytes')})
 (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
