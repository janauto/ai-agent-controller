"""Render actual exported BRep tessellation and create a portable GLB preview."""
from pathlib import Path
import json,struct,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

P=Path(__file__).resolve().parent
meshes=json.loads((P/'mesh-preview.json').read_text())
D=json.loads((P/'parameters.json').read_text())
allfaces=[];allcolors=[]
light=np.array([-.5,.8,1.]);light/=np.linalg.norm(light)
for m in meshes:
    if m['name']=='PCB_FIXED':continue
    v=np.asarray(m['vertices']);v=v[:,[0,2,1]]
    f=v[np.asarray(m['triangles'])]
    n=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    diffuse=np.maximum(0,np.sum(n*light,axis=1))
    c=np.clip(np.array(m['color'])*(0.66+.34*diffuse[:,None]),0,1)
    allfaces.append(f);allcolors.append(c)
faces=np.concatenate(allfaces);colors=np.concatenate(allcolors)
fig=plt.figure(figsize=(14,8),dpi=140,facecolor='#f3f4f0')
for i,azim in enumerate([135,45]):
    ax=fig.add_subplot(1,2,i+1,projection='3d',computed_zorder=False)
    ax.set_facecolor('#f3f4f0')
    coll=Poly3DCollection(faces,facecolors=colors,edgecolors='none',linewidth=0,zsort='average',antialiased=False)
    ax.add_collection3d(coll)
    ax.set_xlim(-38,38);ax.set_ylim(-38,38);ax.set_zlim(-2,123)
    ax.set_box_aspect((76,76,125));ax.view_init(elev=17,azim=azim);ax.set_proj_type('ortho');ax.set_axis_off()
fig.suptitle('ID-07 / MD-R4   |   Common L/R plane: 16 deg toward right thumb (+X)',fontsize=17,color='#17392e',y=.97)
fig.text(.25,.9,'Finger-key side',ha='center',fontsize=13,color='#24443a')
fig.text(.75,.9,'Thumb approach side',ha='center',fontsize=13,color='#24443a')
fig.text(.08,.06,'Rendered from the delivered 3D model. STEP / FCStd in millimetres.\nFixed PCB reference: 24 x 94.5 x 1.2 mm. Concept geometry; MD and physical validation pending.',fontsize=10,color='#52625b')
fig.subplots_adjust(left=0,right=1,top=.87,bottom=.1,wspace=-.12)
fig.savefig(P/'ID07_MD-R4_实际3D预览.png',facecolor=fig.get_facecolor())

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
    gmeshes.append({'name':m['label'],'primitives':[{'attributes':{'POSITION':pos,'NORMAL':normal_idx},'indices':ind,'material':len(materials)-1}]})
    node={'name':m['label'],'mesh':len(gmeshes)-1,'scale':[.001,.001,.001]}
    nodes.append(node)
gltf={'asset':{'version':'2.0','generator':'ID07 FreeCAD BRep tessellation'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],
      'nodes':nodes,'meshes':gmeshes,'materials':materials,'buffers':[{'byteLength':len(buffer)}],
      'bufferViews':views,'accessors':accessors}
raw=json.dumps(gltf,ensure_ascii=False,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4)
buffer+=b'\0'*((-len(buffer))%4)
total=12+8+len(raw)+8+len(buffer)
(P/'ID07_MD-R4_预览.glb').write_bytes(struct.pack('<III',0x46546C67,2,total)+struct.pack('<II',len(raw),0x4E4F534A)+raw+struct.pack('<II',len(buffer),0x004E4942)+buffer)
print('Preview and GLB created',total)
