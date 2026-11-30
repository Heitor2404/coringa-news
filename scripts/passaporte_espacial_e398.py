"""E398: inventory of a pinned GLB, never inferred semantic or motion authorization."""
import hashlib, json, struct
from collections import Counter
from pathlib import Path
def inspect_glb(raw, expected_sha):
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=expected_sha:raise ValueError('ASSET_HASH')
    if len(raw)<20:raise ValueError('GLB_HEADER')
    magic,version,total=struct.unpack_from('<4sII',raw)
    size,kind=struct.unpack_from('<II',raw,12)
    if magic!=b'glTF' or version!=2 or total!=len(raw) or kind!=0x4e4f534a or 20+size>total:raise ValueError('GLB_HEADER')
    doc=json.loads(raw[20:20+size])
    nodes=doc.get('nodes',[]);meshes=doc.get('meshes',[]);materials=doc.get('materials',[])
    if not nodes or not meshes or len(nodes)>10000:raise ValueError('GLB_STRUCTURE')
    if any(x.get('uri') and not x['uri'].startswith('data:') for k in ('buffers','images') for x in doc.get(k,[])):raise ValueError('EXTERNAL_RESOURCE')
    names=Counter(n.get('name') for n in nodes if n.get('name'))
    parents={}
    for i,n in enumerate(nodes):
        for child in n.get('children',[]):
            if type(child) is not int or not 0<=child<len(nodes) or child in parents:raise ValueError('NODE_HIERARCHY')
            parents[child]=i
    for i in range(len(nodes)):
        seen=set()
        while i in parents:
            if i in seen:raise ValueError('NODE_CYCLE')
            seen.add(i);i=parents[i]
    inventory=[]
    for i,n in enumerate(nodes):
        name=n.get('name')
        mesh=n.get('mesh')
        if mesh is not None and (type(mesh) is not int or not 0<=mesh<len(meshes)):raise ValueError('MESH_REF')
        inventory.append({'index':i,'name':name,'unique_name':bool(name and names[name]==1),'parent':parents.get(i),'mesh':mesh,'skin':n.get('skin'),'children':n.get('children',[])})
    return {'schema':'coringa.spatial.passport.inventory.v1','sha256':digest,'publish':False,'commercial_clearance':'pending','nodes':inventory,'mesh_count':len(meshes),'materials':[{'index':i,'name':m.get('name'),'alpha_mode':m.get('alphaMode','OPAQUE'),'double_sided':m.get('doubleSided',False),'extensions':sorted(m.get('extensions',{}))} for i,m in enumerate(materials)],'animations_count':len(doc.get('animations',[])),'skins_count':len(doc.get('skins',[])),'extensions_used':doc.get('extensionsUsed',[]),'capabilities_verified':[],'semantic_bindings':'pending','motion_validation':'pending'}
def main():
    import os
    case=os.environ['MAP_CASE'];root=Path('motor4/public/e397f')
    meta=json.loads((root/(case+'.asset.json')).read_text())
    report=inspect_glb((root/(case+'.glb')).read_bytes(),meta['sha256'])
    report['provider_metadata_declared']={'units':meta['provider_metadata'].get('units'),'dimensions':meta['provider_metadata'].get('dimensions'),'license':meta['provider_metadata'].get('license')}
    out=Path('qa_spatial_e397m1');out.mkdir(exist_ok=True)
    (out/'passport.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
