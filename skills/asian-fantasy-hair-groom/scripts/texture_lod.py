"""Exact geometry-preserving texture LOD candidates with optional raw RGBA mip sidecars."""
import argparse, copy, hashlib, io, json, struct
from pathlib import Path
import numpy as np
from PIL import Image
import runtime_asset_qa as qa


def shrink(a, size):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((size,size),Image.Resampling.BOX)).copy()


def coverage(a, cutoff):
    return float((a >= cutoff).mean())


def scaled_alpha(a, target, cutoff):
    # Fixed finite search; retain least adjustment on tied quantized coverage.
    best=None
    for s in np.r_[np.linspace(.5,2.,301),1.]:
        q=np.rint(np.clip(a*s,0,1)*255).astype(np.uint8)
        cov=coverage(q/255.,cutoff);key=(abs(cov-target),abs(s-1),s)
        if best is None or key<best[0]:best=(key,q,float(s),cov)
    return best[1:]


def srgb_decode(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)


def srgb_encode(x):
    x=np.clip(x,0,1);return np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)


def rgba(a):
    return np.rint(np.clip(a,0,1)*255).astype(np.uint8)


def downsample(maps,size):
    base,norm,mr=[a.astype(float)/255 for a in maps];alpha=base[...,3];weight=shrink(alpha,size);den=np.maximum(weight,1e-8)
    rgb=np.stack([shrink(srgb_decode(base[...,k])*alpha,size)/den for k in range(3)],axis=2)
    b=rgba(np.dstack([srgb_encode(rgb),weight]));v=np.stack([shrink((norm[...,k]*2-1)*alpha,size)/den for k in range(3)],axis=2);ln=np.linalg.norm(v,axis=2);v[ln<1e-6]=[0,0,1];v/=np.linalg.norm(v,axis=2,keepdims=True)
    n=rgba(np.dstack([(v+1)/2,np.ones_like(weight)]));m=rgba(np.stack([shrink(mr[...,k],size) for k in range(4)],axis=2));return [b,n,m]


def read_maps(path):
    j,view,acc,sha=qa.glb(path);m=j['materials'][0];pm=m['pbrMetallicRoughness'];ids=[j['textures'][s['index']]['source'] for s in [pm['baseColorTexture'],m['normalTexture'],pm['metallicRoughnessTexture']]]
    qa.require(len(j['images'])==3 and len(set(ids))==3,'three distinct embedded maps required')
    maps=[np.array(Image.open(io.BytesIO(view(j['images'][i]['bufferView'])[0])).convert('RGBA')) for i in ids]
    return j,view,acc,sha,ids,maps


def rewrite(src,dst,size,rects):
    old=qa.inspect(src);j,view,acc,sha,ids,maps=read_maps(src);cutoff=old['alpha_cutoff'];width=maps[0].shape[0];qa.require(width==512 and size in (512,256,128),'unsupported texture size');factor=width//size
    candidate=[x.copy() for x in maps] if factor==1 else downsample(maps,size);swatches=[]
    for x,y,w,h in rects:
        qa.require(all(z%factor==0 for z in (x,y,w,h)) and 0<=x<x+w<=width and 0<=y<y+h<=width,'unaligned or invalid swatch')
        a=maps[0][y:y+h,x:x+w,3]/255.;sl=np.s_[y//factor:(y+h)//factor,x//factor:(x+w)//factor];q=candidate[0][sl][...,3];target=coverage(a,cutoff);before=coverage(q/255.,cutoff);out,s,after=scaled_alpha(q/255.,target,cutoff);candidate[0][sl][...,3]=out;swatches.append({'target':target,'raw':before,'scaled':after,'scale':s})
    # Replace only image bufferViews. All geometry/UV accessors stay byte-identical.
    replacements={}
    for i,img in zip(ids,candidate):
        b=io.BytesIO();Image.fromarray(img).save(b,format='PNG',optimize=True);replacements[j['images'][i]['bufferView']]=b.getvalue()
    binary=bytearray();j=copy.deepcopy(j)
    for i,v in enumerate(j['bufferViews']):
        binary.extend(b'\0'*((-len(binary))%4));data=replacements[i] if i in replacements else view(i)[0];v['byteOffset']=len(binary);v['byteLength']=len(data);binary.extend(data)
    j['buffers'][0]['byteLength']=len(binary);binary.extend(b'\0'*((-len(binary))%4));head=json.dumps(j,separators=(',',':')).encode();head+=b' '*((-len(head))%4);dst.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(head)+len(binary))+struct.pack('<II',len(head),0x4e4f534a)+head+struct.pack('<II',len(binary),0x004e4942)+binary)
    new=qa.inspect(dst);_,_,new_acc,_=qa.glb(dst);qa.require(all(np.array_equal(acc(i),new_acc(i)) for i in range(len(j['accessors']))),'geometry changed')
    # Optional custom alpha mips for explicit engine integration, not embedded GLB levels.
    mip=[];blob=bytearray();base=candidate[0];target=coverage(base[...,3]/255.,cutoff);s=size
    while True:
        level=base.copy() if s==size else downsample(candidate,s)[0];raw=coverage(level[...,3]/255.,cutoff);q,scale,cov=scaled_alpha(level[...,3]/255.,target,cutoff);level[...,3]=q
        mip.append({'size':s,'offset':len(blob),'bytes':level.nbytes,'target':target,'raw':raw,'scaled':cov,'scale':scale,'quantization_limit':s==1});blob.extend(level.tobytes())
        if s==1:break
        s//=2
    dst.with_suffix('.rgba').write_bytes(blob);dst.with_suffix('.mips.json').write_text(json.dumps({'format':'RGBA8 sRGB RGB linear alpha; rows top-down; Three.js flipY=false','glb_sha256':new['sha256'],'sha256':hashlib.sha256(blob).hexdigest(),'levels':mip},indent=2)+'\n')
    return {'source_sha256':sha,'candidate_sha256':new['sha256'],'size':size,'triangles':new['triangles'],'geometry_exact':True,'baseline_bytes':old['rgba8_full_mip_estimate_bytes'],'candidate_bytes':new['rgba8_full_mip_estimate_bytes'],'encoded_glb_bytes':[src.stat().st_size,dst.stat().st_size],'mean_tile_raw_error':float(np.mean([abs(r['raw']-r['target']) for r in swatches])),'mean_tile_scaled_error':float(np.mean([abs(r['scaled']-r['target']) for r in swatches])),'mips':mip,'visual_gate':'REVIEW_REQUIRED'}


def run(source,manifest,out):
    source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=False);rects=[s['rect_px'] for s in json.loads(Path(manifest).read_text())['swatches']];rows={k:rewrite(source/(k+'.glb'),out/(k+'.glb'),s,rects) for k,s in [('LOD0',512),('LOD1',256),('LOD2',128)]};report={'scope':'texture-only candidate, no measured VRAM or production approval','lods':rows};(out/'texture-report.json').write_text(json.dumps(report,indent=2)+'\n');return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('manifest');p.add_argument('output');a=p.parse_args();run(a.source,a.manifest,a.output)
