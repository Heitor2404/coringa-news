"""Pinned scientific coordinates -> reviewed representation. No inferred atomic bonds."""
import os,json,math
from collections import defaultdict
from pathlib import Path
from scripts.scientific_assets_e401 import CAT,cached_or_fetch,inspect,digest
ROOT=Path('qa_exatas_e4013')
def dna(raw):
    residues=defaultdict(dict)
    for s in raw.decode('ascii').splitlines():
        if not s.startswith('ATOM  ') or s[16] not in (' ','A'):continue
        name=s[12:16].strip().replace('*',"'");base=s[17:20].strip();chain=s[21];seq=int(s[22:26]);ins=s[26]
        p=[float(s[i:i+8]) for i in (30,38,46)]
        if not all(math.isfinite(x) for x in p):raise ValueError('COORD')
        k=(chain,seq,ins,base)
        if name in residues[k]:raise ValueError('ATOM_DUPLICATE')
        residues[k][name]=p
    strands={}
    for (chain,seq,ins,base),atoms in sorted(residues.items()):
        if base not in ('DA','DT','DG','DC') or "C1'" not in atoms:raise ValueError('DNA_RESIDUE')
        # Ring atom centroids represent nucleobases; sugar C1' is a trace anchor, not a covalent backbone bond.
        ring=[p for n,p in atoms.items() if n in ('N1','C2','N3','C4','C5','C6','N7','C8','N9')]
        if len(ring)<6:raise ValueError('DNA_RING')
        center=[sum(p[i] for p in ring)/len(ring) for i in range(3)]
        strands.setdefault(chain,[]).append({'seq':seq,'base':base[-1],'sugar':atoms["C1'"],'center':center})
    a,b=strands['A'],strands['B']
    if len(a)!=12 or len(b)!=12 or set(strands)!=set('AB'):raise ValueError('DNA_ASSEMBLY')
    pairs=[]
    for x,y in zip(a,reversed(b)):
        if {'A':'T','T':'A','G':'C','C':'G'}[x['base']]!=y['base']:raise ValueError('DNA_COMPLEMENT')
        dist=math.dist(x['center'],y['center'])
        if not 3<=dist<=9:raise ValueError('DNA_PAIR_GEOMETRY')
        pairs.append({'a':x,'b':y,'distance_angstrom':dist})
    return {'strands':[a,b],'pairs':pairs,'representation':'sugar trace and base centroids; connectors schematic, not atom bonds'}
def main():
    ROOT.mkdir(exist_ok=True);case=os.environ['MAP_CASE']
    if case=='dna':
        rec=next(r for r in json.loads(CAT.read_text())['assets'] if r['id']=='1bna')
        raw,origin=cached_or_fetch(rec);assert origin=='private_cache' and digest(raw)==rec['expected_sha256']
        inv=inspect(rec,raw);data=dna(raw)
        p={'kind':'dna','duration':240,'title':'Dupla hélice','source':'https://www.rcsb.org/structure/1BNA','data':data}
        evidence={'publish':False,'source':rec,'sha256':digest(raw),'inventory':inv,'assembly_review':'RCSB biological assembly 1 chains A/B, both 12 residues; complementary pairing checked in coordinates','credit':'Drew et al. (1981), PDB 1BNA, doi:10.1073/pnas.78.4.2179'}
    else:
        assert case=='waves'
        p={'kind':'waves','duration':240,'title':'Interferência de ondas','source':'https://openstax.org/books/university-physics-volume-1/pages/16-5-interference-of-waves','amplitude':54,'sigma':52}
        evidence={'publish':False,'source':p['source'],'representation':'two Gaussian pulses of equal amplitude on linear medium, sum at each x; illustrative units/time, not measured wave'}
    (ROOT/'props.json').write_text(json.dumps({'plan':p,'probe':True},ensure_ascii=False))
    (ROOT/'evidence.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
