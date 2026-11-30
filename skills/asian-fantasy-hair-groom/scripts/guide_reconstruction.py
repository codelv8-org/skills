"""Reviewed root-to-tip strokes -> calibrated 3D guides. No learned inference.
Use orthographic cameras from hashed v0.3 reference evidence, indexed confirmed
correspondences or explicit single-view signed normal-depth priors. Reject ambiguity.
"""
import argparse, copy, json, math, zipfile
from pathlib import Path
import numpy as np
import hair_ir as hi
import vision_reference as vr


def require(ok, msg):
    if not ok: raise ValueError(msg)


def camera(view):
    c=view.get('camera'); require(isinstance(c,dict) and c.get('status')=='calibrated' and c.get('kind')=='orthographic_affine_px' and bool(c.get('basis')), 'verified orthographic camera required')
    m=np.asarray(c['matrix'],dtype=float); require(m.shape==(2,4) and np.isfinite(m).all(),'invalid camera'); a=m[:,:3]; b=m[:,3]; s=np.linalg.norm(a,axis=1)
    require(min(s)>0 and abs(s[0]/s[1]-1)<1e-5 and abs(np.dot(a[0],a[1]))/(s[0]*s[1])<1e-5,'camera not orthogonal/equal scale')
    return a,b,np.cross(a[0],a[1])/(s[0]*s[1])


def checked_mask(view, folder):
    p=vr.resolve(folder,view['mask_file']); require(hi.digest(p)==view['mask_sha256'],'reviewed mask hash mismatch')
    w,h=view['crop_size_px']; return vr.binary_mask(p,(h,w))


def inside(mask, points):
    xy=np.asarray(points,dtype=float); require(xy.ndim==2 and xy.shape[1]==2 and np.isfinite(xy).all(),'invalid pixel samples')
    h,w=mask.shape; require(np.all(xy>=0) and np.all(xy[:,0]<=w-1) and np.all(xy[:,1]<=h-1),'stroke outside image')
    # Sample entire segment at <= 1 px intervals to catch holes between reviewed points.
    for a,b in zip(xy[:-1],xy[1:]):
        n=int(np.ceil(np.linalg.norm(b-a)))+1;z=np.linspace(a,b,max(n,2));x,y=np.rint(z).astype(int).T
        if not mask[y,x].all():return False
    x,y=np.rint(xy).astype(int).T; return bool(mask[y,x].all())


def trace_axial(view, folder, root_px, initial_direction, step_px=1.5, max_steps=160, max_turn_deg=55):
    """Trace unsigned local orientation using a reviewed signed root tangent.
    Terminates at invalid mask/field, excessive curvature, or repeated location.
    This yields 2D suggestions, not confirmed matched observations.
    """
    require(0.5<=step_px<=4 and type(max_steps)==int and 1<=max_steps<=4096 and 5<=max_turn_deg<=85,'invalid trace limits')
    mask=checked_mask(view,folder);o=view['orientation'];p=vr.resolve(folder,o['file']);require(hi.digest(p)==o['sha256'],'orientation evidence hash mismatch')
    with zipfile.ZipFile(p) as z:
        require(sum(f.file_size for f in z.infolist())<=220_000_000,'orientation archive exceeds uncompressed cap')
    with np.load(p,allow_pickle=False) as d:
        angle=np.asarray(d['angle_rad']);valid=np.asarray(d['valid'],dtype=bool)
    require(angle.shape==valid.shape==mask.shape,'orientation shape mismatch')
    q=np.asarray(root_px,float);t=np.asarray(initial_direction,float);require(q.shape==(2,) and t.shape==(2,) and np.isfinite(q).all() and np.isfinite(t).all() and np.linalg.norm(t)>1e-9 and inside(mask,[q]),'reviewed root and signed tangent required')
    t=t/np.linalg.norm(t);out=[q.tolist()];reason='step_budget';cos=math.cos(math.radians(max_turn_deg))
    for _ in range(max_steps):
        x,y=np.rint(q).astype(int)
        if not valid[y,x] or not np.isfinite(angle[y,x]):reason='low_coverage';break
        u=np.array([np.cos(angle[y,x]),np.sin(angle[y,x])]);u=u if np.dot(u,t)>=0 else -u
        if np.dot(u,t)<cos:reason='turn_limit';break
        q2=q+step_px*u
        try:
            ok=inside(mask,[q2,(q+q2)/2])
        except ValueError:ok=False
        if not ok:reason='mask_boundary';break
        if len(out)>5 and np.min(np.linalg.norm(np.asarray(out[:-3])-q2,axis=1))<step_px*.65:reason='loop';break
        out.append(q2.tolist());q=q2;t=u
    return {'status':'SUGGESTION_REVIEW_REQUIRED','view_id':view['id'],'points_px':out,'stop_reason':reason,'basis':'reviewed signed initial tangent; axial field sign continued locally, not observed polarity'}


def fit_samples(observations, views, masks, single_depth=None, max_error_px=2):
    require(1<=len(observations)<=16 and 0<max_error_px<=4,'invalid fitting bounds')
    ids=[o['view_id'] for o in observations];require(len(set(ids))==len(ids),'duplicate view')
    arrays=[];aa=[];bb=[];normals=[]
    for o in observations:
        require(o.get('reviewed') is True and o.get('root_to_tip') is True and bool(o.get('basis')),'reviewed signed stroke required')
        require(o['view_id'] in views and o['view_id'] in masks,'unknown view');v=views[o['view_id']];p=np.asarray(o['points_px'],float);require(inside(masks[o['view_id']],p),'stroke leaves reviewed mask');require(2<=len(p)<=1024,'invalid stroke sample count');require(not arrays or len(arrays[0])==len(p),'confirmed samples must correspond by index')
        a,b,n=camera(v);arrays.append(p);aa.append(a);bb.append(b);normals.append(n)
    A=np.vstack(aa);Y=np.concatenate([p-b for p,b in zip(arrays,bb)],axis=1)
    if len(ids)==1:
        require(isinstance(single_depth,dict) and single_depth.get('approved') is True and single_depth.get('kind')=='authored_normal_coordinate_m' and bool(single_depth.get('basis')),'single-view metric depth is unknown; approved explicit prior required')
        z=np.asarray(single_depth['values_m'],float);require(z.shape==(len(arrays[0]),) and np.isfinite(z).all() and np.abs(z).max()<=5,'invalid authored depth prior')
        # Scale normal row in pixel/meter to avoid a meaningless condition ratio.
        s=np.linalg.norm(A[0]);A=np.vstack([A,s*normals[0]]);Y=np.column_stack([Y,s*z]);status='inferred'
    else:
        require(single_depth is None,'do not mix multi-view fits with a single-view prior');status='observed_projection'
    require(np.linalg.matrix_rank(A)==3 and np.linalg.cond(A)<=100,'degenerate/ill-conditioned cameras')
    pts=np.linalg.lstsq(A,Y.T,rcond=None)[0].T
    require(np.isfinite(pts).all() and np.max(np.abs(pts))<=5,'implausible fit outside supported head-local bounds')
    require(np.all(np.linalg.norm(np.diff(pts,axis=0),axis=1)>1e-7),'duplicate 3D samples')
    residual=max(float(np.max(np.linalg.norm(pts@a.T+b-p,axis=1))) for p,a,b in zip(arrays,aa,bb))
    require(residual<=max_error_px,'reprojection residual exceeds threshold')
    return pts,status,residual,float(np.linalg.cond(A))


def build(manifest, workspace):
    require(manifest.get('schema_version')=='0.4.0' and manifest.get('scope') in ('synthetic_diagnostic','authored_candidate'),'invalid guide-fit contract')
    analysis=vr.resolve(workspace,manifest['analysis']);scalp=vr.resolve(workspace,manifest['scalp']);require(hi.digest(analysis)==manifest['analysis_sha256'] and hi.digest(scalp)==manifest['scalp_sha256'],'input evidence hash mismatch')
    ir=hi.from_legacy({'units':'m','guides':[],'seed':manifest.get('seed',0)},analysis);r=ir['reference']['report'];views={v['id']:v for v in r['views']}; masks={k:checked_mask(v,analysis.parent) for k,v in views.items()};mesh=hi.load(scalp)
    require(mesh['coordinate_system']==hi.FRAME,'scalp frame mismatch');verts=np.asarray(mesh['vertices_m'],float);faces=np.asarray(mesh['triangles']);require(verts.ndim==2 and verts.shape[1]==3 and np.isfinite(verts).all() and faces.ndim==2 and faces.shape[1]==3 and np.issubdtype(faces.dtype,np.integer) and faces.min()>=0 and faces.max()<len(verts),'invalid scalp mesh')
    ir['scope']='diagnostic' if manifest['scope']=='synthetic_diagnostic' else 'authored_candidate';ir['scalp']={'format':'triangulated_head_local_json','sha256':manifest['scalp_sha256'],'triangle_count':len(faces),'source':manifest['scalp_basis']}; ir['regions']=copy.deepcopy(manifest['regions']);ids={v['id'] for v in ir['regions']};out=[]
    require(1<=len(manifest['strokes'])<=2048,'invalid stroke count')
    for g in manifest['strokes']:
        require(g.get('correspondence_confirmed') is True and bool(g.get('basis')) and g['region'] in ids,'reviewed correspondence and region required')
        p,status,resid,cond=fit_samples(g['observations'],views,masks,g.get('single_depth_prior'))
        b=copy.deepcopy(g['root_binding']);require(b.get('kind')=='scalp_barycentric' and type(b['triangle'])==int and 0<=b['triangle']<len(faces),'exact scalp binding required')
        w=np.asarray(b['barycentric'],float);require(w.shape==(3,) and np.isfinite(w).all() and np.all(w>=0) and abs(w.sum()-1)<1e-6,'invalid barycentric weights');root=w@verts[faces[b['triangle']]];delta=float(np.linalg.norm(root-p[0]));require(delta<=0.0005,'fitted root too far from exact scalp');p[0]=root
        # Pin only the fitted root and recheck projected geometry after modification.
        max_px=max(float(np.max(np.linalg.norm(p@camera(views[o['view_id']])[0].T+camera(views[o['view_id']])[1]-np.asarray(o['points_px']),axis=1))) for o in g['observations']);require(max_px<=2,'root pin violates reprojection threshold')
        width=float(g.get('diagnostic_width_m',0.004));require(0.0001<=width<=0.05,'invalid diagnostic card width');f=np.linspace(0,1,len(p));axis=np.eye(3)[int(np.argmin(abs((p[1]-p[0])/np.linalg.norm(p[1]-p[0]))))]
        ir['guides'].append({'id':g['id'],'region':g['region'],'points_m':p.tolist(),'root_binding':b,'evidence':{'status':status,'basis':g['basis']+('; explicit approved depth prior: '+g['single_depth_prior']['basis'] if status=='inferred' else '; confirmed indexed calibrated samples'),'view_ids':[o['view_id'] for o in g['observations']]},'card_profile':{'widths_m':(width*(.8+.2*np.sin(np.pi*f))*(1-.87*f**3)).tolist(),'width_axis':axis.tolist(),'uv_rect':[0,0,1,1],'cross_segments':2,'bow':.12},'legacy_extensions':{}})
        out.append({'guide_id':g['id'],'status':status,'samples':len(p),'max_reprojection_px':max_px,'pre_pin_root_error_m':delta,'condition':cond})
    hi.validate_ir(ir);check=hi.verify_bindings(ir,scalp);require(check['status']=='PASS','scalp binding failed');return ir,{'status':'PASS_FIT_ONLY','scope':'reviewed sparse indexed strokes; not a full reference reconstruction','guides':out,'scalp_bindings':check,'unknown_hidden_geometry':True,'automatic_matching':'NOT_IMPLEMENTED','automatic_depth':'NOT_IMPLEMENTED','automatic_segmentation':'NOT_IMPLEMENTED'}


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True);f=sub.add_parser('fit');f.add_argument('manifest');f.add_argument('output');t=sub.add_parser('trace');t.add_argument('analysis');t.add_argument('view');t.add_argument('output');t.add_argument('--root',nargs=2,type=float,required=True);t.add_argument('--direction',nargs=2,type=float,required=True);a=p.parse_args();out=Path(a.output)
    if a.cmd=='fit':
        m=Path(a.manifest);ir,report=build(hi.load(m),m.parent);out.mkdir(parents=True,exist_ok=False);hi.dump(out/'fitted.hairir.json',ir);hi.dump(out/'fit-report.json',report)
    else:
        path=Path(a.analysis);v=next(v for v in hi.load(path)['views'] if v['id']==a.view);require(not out.exists(),'output exists');hi.dump(out,trace_axial(v,path.parent,a.root,a.direction))
if __name__=='__main__':main()
