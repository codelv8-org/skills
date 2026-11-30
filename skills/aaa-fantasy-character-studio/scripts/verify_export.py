"""Check exact native GLB scalp attachment surface against immutable MeshIR handoff.
Not a general glTF validator; only native v2 compiler's single-primitive layout.
"""
import argparse,json,math,struct
from pathlib import Path
from hair_ready import need,sha,dump,load,verify
from native_mesh import mesh_part

def compare(source,selection,scalp_dir,glb):
    handoff=verify(source,selection,scalp_dir); ir=load(source);scalp=load(scalp_dir/'scalp.json')
    need(glb.stat().st_size<=128*1024*1024,'GLB exceeds byte budget');raw=glb.read_bytes();magic,version,total=struct.unpack_from('<4sII',raw)
    need(magic==b'glTF' and version==2 and total==len(raw),'invalid GLB header');n,kind=struct.unpack_from('<I4s',raw,12);need(kind==b'JSON','missing JSON');d=json.loads(raw[20:20+n]);bsize,btype=struct.unpack_from('<I4s',raw,20+n);need(btype==b'BIN\0' and 28+n+bsize==len(raw),'invalid BIN');data=raw[28+n:]
    need(d['asset']['generator'].startswith('AAA Fantasy Character Studio native kernel'),'native compiler GLB only')
    def accessor(i,typ,comp,k):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];need(a['type']==typ and a['componentType']==comp and 'sparse' not in a and 'byteStride' not in v and v['buffer']==0,'unsupported accessor');fmt={5126:'f',5125:'I',5123:'H'}[comp];width=struct.calcsize(fmt);o=v.get('byteOffset',0)+a.get('byteOffset',0);count=a['count'];length=count*k*width;need(0<count<=900000 and 0<=o<=len(data)-length and o+length<=v.get('byteOffset',0)+v['byteLength'],'invalid buffer range');return list(struct.iter_unpack('<'+fmt*k,data[o:o+length]))
    expected_ids={p['id'] for p in ir['parts']};mesh_nodes=[node for node in d['nodes'] if 'mesh' in node];need(len(mesh_nodes)==len(expected_ids) and {node['name'] for node in mesh_nodes}==expected_ids,'unexpected mesh node/part: possible modified export')
    nodes=[node for node in mesh_nodes if node['name']==handoff['source_part']];need(len(nodes)==1,'missing or duplicate source part');node=nodes[0];need(not ({'matrix','rotation','scale','translation'}&set(node)),'unsupported mesh transform');prim=d['meshes'][node['mesh']]['primitives'];need(len(prim)==1 and prim[0].get('mode',4)==4,'unsupported primitive');p=prim[0];a=p['attributes'];verts=accessor(a['POSITION'],'VEC3',5126,3);idx=[v[0] for v in accessor(p['indices'],'SCALAR',5125,1)];need(len(idx)%3==0,'bad triangle count');tris=list(zip(idx[::3],idx[1::3],idx[2::3]));src=mesh_part(next(v for v in ir['parts'] if v['id']==handoff['source_part']));need(tris==src['triangles'] and len(verts)==len(src['positions']),'source topology differs from exact export')
    joint_rows=accessor(a['JOINTS_0'],'VEC4',5123,4);weights=accessor(a['WEIGHTS_0'],'VEC4',5126,4);skin=d['skins'][node['skin']];head_indices=[j for j,nd in enumerate(skin['joints']) if d['nodes'][nd]['name']==handoff['head_joint']];need(len(head_indices)==1,'head joint identity missing');head_index=head_indices[0]
    ox,oy,oz=handoff['head_origin_body_m'];dist=[]
    for i,j in enumerate(handoff['source_vertex_indices']):
        x,y,z=scalp['vertices_m'][i];back=(x+ox,z+oy,-y+oz);dist.append(math.dist(back,verts[j]));need(all(w>=0 for w in weights[j]) and abs(sum(weights[j])-1)<1e-6 and abs(sum(w for v,w in zip(joint_rows[j],weights[j]) if v==head_index)-1)<1e-6,'exported scalp weight not rigid head')
    need(max(dist)<=1e-6,'exported scalp moved over 1 micrometer from source (float32 tolerance)')
    return {'status':'PASS','scope':'native GLB exact bind-pose scalp surface only','glb_sha256':sha(raw),'scalp_sha256':handoff['scalp']['sha256'],'max_surface_error_m':max(dist),'tolerance_m':1e-6,'triangle_topology_match':True,'rigid_head_weights':'PASS','export_mesh_part_ids_match':True,'animation_deformation':'NOT_TESTED','full_gltf_validator':'NOT_TESTED'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('selection',type=Path);p.add_argument('scalp_dir',type=Path);p.add_argument('glb',type=Path);p.add_argument('--report',type=Path);a=p.parse_args()
    try:
        r=compare(a.source,a.selection,a.scalp_dir,a.glb);print(json.dumps(r,indent=2));
        if a.report: a.report.write_bytes(dump(r))
    except (OSError,ValueError,KeyError,TypeError,IndexError,struct.error) as e: print('BLOCKED:',e);raise SystemExit(1)
