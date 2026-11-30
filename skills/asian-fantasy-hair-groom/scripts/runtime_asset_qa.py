"""Strict, narrow GLB hair-card material and offline texture diagnostic (not engine QA)."""
import argparse, hashlib, io, json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image


def require(ok, message):
    if not ok:
        raise ValueError(message)


def glb(path):
    b=Path(path).read_bytes()
    require(len(b)>=28 and struct.unpack_from('<4sII',b)==(b'glTF',2,len(b)), 'invalid GLB header')
    n,kind=struct.unpack_from('<II',b,12)
    require(kind==0x4e4f534a and n%4==0 and 20+n+8<=len(b), 'invalid JSON chunk')
    j=json.loads(b[20:20+n]);m,k=struct.unpack_from('<II',b,20+n)
    require(k==0x004e4942 and m%4==0 and 28+n+m==len(b),'expected one exact BIN chunk')
    binary=b[28+n:];require(len(j['buffers'])==1 and 'uri' not in j['buffers'][0] and 0<=m-j['buffers'][0]['byteLength']<=3,'external or malformed buffer')
    def view(i):
        v=j['bufferViews'][i];o=v.get('byteOffset',0);l=v['byteLength']
        require(v['buffer']==0 and 0<=o<=o+l<=j['buffers'][0]['byteLength'],'bufferView bounds')
        return binary[o:o+l],v
    def accessor(i):
        a=j['accessors'][i];v,info=view(a['bufferView']);dt={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[a['componentType']];c={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];d=np.dtype(dt);off=a.get('byteOffset',0);n=a['count']
        require('sparse' not in a and not a.get('normalized',False) and info.get('byteStride',c*d.itemsize)==c*d.itemsize and 0<=off<=off+n*c*d.itemsize<=len(v),'unsupported accessor layout')
        return np.frombuffer(v,dtype=d,count=n*c,offset=off).reshape(n,c)
    return j,view,accessor,hashlib.sha256(b).hexdigest()


def inspect(path):
    j,view,acc,sha=glb(path)
    require(len(j['meshes'])==len(j['materials'])==1 and len(j['meshes'][0]['primitives'])==1,'single hair primitive required')
    p=j['meshes'][0]['primitives'][0];m=j['materials'][p['material']];a=p['attributes'];idx=acc(p['indices']).ravel();v=acc(a['POSITION']);uv=acc(a['TEXCOORD_0']);norm=acc(a['NORMAL'])
    require(p.get('mode',4)==4 and len(idx)%3==0 and len(idx)>0 and idx.dtype.kind=='u' and idx.max()<len(v),'invalid indexed triangles')
    require(v.shape==norm.shape==(len(uv),3) and uv.shape[1]==2 and len(v)>0,'invalid vertex shape')
    require(all(np.isfinite(q).all() for q in (v,uv,norm)) and (uv>=-1e-6).all() and (uv<=1+1e-6).all(),'nonfinite or out of range geometry/UV')
    require(np.max(abs(np.linalg.norm(norm,axis=1)-1))<.01,'invalid unit normals')
    tri=v[idx.reshape(-1,3)];require(np.min(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1))>1e-12,'degenerate face')
    require(m.get('alphaMode')=='MASK' and m.get('doubleSided') is True,'expected MASK and doubleSided')
    cutoff=m.get('alphaCutoff',.5);require(0<cutoff<1,'invalid cutoff')
    pm=m['pbrMetallicRoughness'];specs={'basecolor':pm['baseColorTexture'],'normal':m['normalTexture'],'metallic_roughness':pm['metallicRoughnessTexture']};maps={};sizes={};encoded={}
    for name,spec in specs.items():
        require(spec.get('texCoord',0)==0 and not spec.get('extensions'),'unsupported texture coordinates')
        t=j['textures'][spec['index']];im=j['images'][t['source']];require(im['mimeType']=='image/png' and 'uri' not in im,'embedded PNG required')
        data,_=view(im['bufferView']);encoded[name]=len(data)
        with Image.open(io.BytesIO(data)) as img:
            require(img.format=='PNG' and max(img.size)<=4096 and min(img.size)>0,'unsupported image dimensions')
            maps[name]=np.array(img.convert('RGBA'));sizes[name]=list(img.size)
    require(len({tuple(s) for s in sizes.values()})==1,'map dimensions differ')
    alpha=maps['basecolor'][...,3];normal=maps['normal'][...,:3].astype(float)/127.5-1;active=alpha>=255*cutoff
    require(active.any() and (~active).any(),'alpha mask has no cutouts or visible pixels')
    length=np.linalg.norm(normal[active],axis=1);require(float(np.min(length))>.1,'zero normal vector')
    mips=[];im=Image.fromarray(alpha);base=float(active.mean())
    while True:
        w,h=im.size;coverage=float((np.asarray(im)>=255*cutoff).mean());mips.append({'width':w,'height':h,'coverage':coverage,'delta_percentage_points':100*(coverage-base)})
        if w==h==1:break
        im=im.resize((max(1,w//2),max(1,h//2)),Image.Resampling.BOX)
    # RGBA8 decoded allocation estimate only; no claim of GPU allocation or actual mip filtering.
    texture_estimate=sum(4*sum(q['width']*q['height'] for q in mips) for _ in maps)
    return {'sha256':sha,'scope':'offline exact GLB/material/texture audit, not engine or Khronos full validator','triangles':int(len(idx)//3),'vertices':len(v),'alpha_mode':'MASK','alpha_cutoff':cutoff,'double_sided':True,'has_authored_tangents':'TANGENT' in a,'normal_length_p05':float(np.percentile(length,5)),'normal_length_p95':float(np.percentile(length,95)),'normal_positive_z_fraction':float((normal[active,2]>0).mean()),'textures_px':sizes,'encoded_texture_bytes':encoded,'rgba8_full_mip_estimate_bytes':texture_estimate,'mesh_accessor_bytes':int(idx.nbytes+v.nbytes+uv.nbytes+norm.nbytes),'mips':mips,'gate':'PASS_STATIC_ONLY','visual_mip_gate':'REVIEW_REQUIRED','engine_runtime':'NOT_TESTED','vram':'NOT_MEASURED'}


def run(root,output):
    root=Path(root);rows={n:inspect(root/(n+'.glb')) for n in ('LOD0','LOD1','LOD2')};require(rows['LOD0']['triangles']>rows['LOD1']['triangles']>rows['LOD2']['triangles'],'LOD triangle ordering');report={'lods':rows,'runtime_status':'NOT_TESTED'};Path(output).write_text(json.dumps(report,indent=2)+'\n');return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cards');p.add_argument('output');a=p.parse_args();print(json.dumps(run(a.cards,a.output),indent=2))
