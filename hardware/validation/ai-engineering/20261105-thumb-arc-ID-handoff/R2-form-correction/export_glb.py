from pathlib import Path
import json,struct,numpy as np
P=Path(__file__).resolve().parent
meshes=[m for m in json.loads((P/'mesh.json').read_text()) if m['group']=='ID_PROPOSED']
buffer=bytearray();views=[];accessors=[];gmeshes=[];materials=[]
def append(a,componentType,atype,target):
    while len(buffer)%4:buffer.append(0)
    offset=len(buffer);buffer.extend(a.tobytes());iv=len(views)
    views.append({'buffer':0,'byteOffset':offset,'byteLength':a.nbytes,'target':target})
    ac={'bufferView':iv,'componentType':componentType,'count':len(a),'type':atype}
    if atype=='VEC3':ac.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
    accessors.append(ac);return len(accessors)-1
nodes=[]
for m in meshes:
    v=np.asarray(m['vertices'],dtype='<f4');t=np.asarray(m['triangles'],dtype='<u4').reshape(-1)
    tf=t.reshape(-1,3);f=v[tf]
    normals=np.zeros_like(v);fn=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
    for column in range(3):np.add.at(normals,tf[:,column],fn)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    pos=append(v,5126,'VEC3',34962);normal_idx=append(normals.astype('<f4'),5126,'VEC3',34962);ind=append(t,5125,'SCALAR',34963)
    materials.append({'name':m['name'],'pbrMetallicRoughness':{'baseColorFactor':m['color']+[1.0],'metallicFactor':0,'roughnessFactor':.68},'doubleSided':True})
    gmeshes.append({'name':m['name'],'primitives':[{'attributes':{'POSITION':pos,'NORMAL':normal_idx},'indices':ind,'material':len(materials)-1}]})
    node={'name':m['name'],'mesh':len(gmeshes)-1,'scale':[.001,.001,.001]}
    nodes.append(node)
gltf={'asset':{'version':'2.0','generator':'ThumbArc FreeCAD BRep tessellation'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],
      'nodes':nodes,'meshes':gmeshes,'materials':materials,'buffers':[{'byteLength':len(buffer)}],
      'bufferViews':views,'accessors':accessors}
raw=json.dumps(gltf,ensure_ascii=False,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4)
buffer+=b'\0'*((-len(buffer))%4)
total=12+8+len(raw)+8+len(buffer)
(P/'ThumbArc_ID_preview.glb').write_bytes(struct.pack('<III',0x46546C67,2,total)+struct.pack('<II',len(raw),0x4E4F534A)+raw+struct.pack('<II',len(buffer),0x004E4942)+buffer)
print('Preview and GLB created',total)
