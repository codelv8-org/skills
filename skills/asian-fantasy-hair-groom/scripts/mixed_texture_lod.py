"""Preserve exact basecolor/alpha; reduce only normal and constant MR maps."""
import argparse, copy, io, json, struct
from pathlib import Path
import numpy as np
from PIL import Image
import runtime_asset_qa as qa
import texture_lod as tl


def full_mip_bytes(size):
    return 4*sum(max(1,size>>i)**2 for i in range(size.bit_length()))


def mixed(src,dst,size):
    baseline=qa.inspect(src);j,view,acc,sha,ids,maps=tl.read_maps(src);qa.require(size in (128,256,512),'invalid normal size')
    b,n,m=maps;qa.require(np.all(m==m[0,0]),'MR not constant; refuse one-pixel replacement')
    normal=n if size==512 else tl.downsample(maps,size)[1];mr=m[:1,:1].copy();replacement={}
    for i,img in [(ids[1],normal),(ids[2],mr)]:
        stream=io.BytesIO();Image.fromarray(img).save(stream,format='PNG',optimize=True);replacement[j['images'][i]['bufferView']]=stream.getvalue()
    # Original basecolor PNG is byte-for-byte retained, including its alpha and metadata.
    j=copy.deepcopy(j);binary=bytearray()
    for i,v in enumerate(j['bufferViews']):
        binary.extend(b'\0'*((-len(binary))%4));data=replacement[i] if i in replacement else view(i)[0];v['byteOffset']=len(binary);v['byteLength']=len(data);binary.extend(data)
    j['buffers'][0]['byteLength']=len(binary);binary.extend(b'\0'*((-len(binary))%4));head=json.dumps(j,separators=(',',':')).encode();head+=b' '*((-len(head))%4);dst.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(head)+len(binary))+struct.pack('<II',len(head),0x4e4f534a)+head+struct.pack('<II',len(binary),0x004e4942)+binary)
    jj,vv,aa,new_sha,new_ids,new_maps=tl.read_maps(dst);qa.require(all(np.array_equal(acc(i),aa(i)) for i in range(len(j['accessors']))),'geometry changed');qa.require(jj['materials']==j['materials'] and jj['textures']==j['textures'],'material binding changed');qa.require(view(j['images'][ids[0]]['bufferView'])[0]==vv(jj['images'][new_ids[0]]['bufferView'])[0] and np.array_equal(b,new_maps[0]),'basecolor PNG changed');qa.require(np.array_equal(m[0,0],new_maps[2][0,0]) and new_maps[2].shape==(1,1,4),'constant MR changed');qa.require(new_maps[1].shape==(size,size,4),'normal dimensions')
    lengths=np.linalg.norm(new_maps[1][...,:3].astype(float)/127.5-1,axis=2);qa.require(float(lengths.min())>.95 and float(lengths.max())<1.05,'invalid normal vectors')
    budget=sum(full_mip_bytes(x) for x in [512,size,1]);return {'source_sha256':sha,'candidate_sha256':new_sha,'basecolor_png_exact':True,'geometry_exact':True,'mr_constant_rgba':m[0,0].tolist(),'texture_sizes':[512,size,1],'source_bytes':baseline['rgba8_full_mip_estimate_bytes'],'candidate_bytes':budget,'glb_bytes':[src.stat().st_size,dst.stat().st_size],'gate':'REVIEW_REQUIRED'}


def run(source,out):
    source=Path(source);out=Path(out);out.mkdir(parents=True,exist_ok=False);rows={k:mixed(source/(k+'.glb'),out/(k+'.glb'),size) for k,size in [('LOD0',512),('LOD1',256),('LOD2',128)]};r={'scope':'exact-alpha mixed map dimensions, decoded memory estimate only','lods':rows};(out/'mixed-report.json').write_text(json.dumps(r,indent=2)+'\n');return r

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('out');a=p.parse_args();run(a.source,a.out)
