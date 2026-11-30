"""Original synthetic scalp-wrap guide brief for the separate Hair Groom compiler.
Not automatic observed hairstyle reconstruction, no production likeness claim.
"""
import argparse, math
from pathlib import Path
import numpy as np
from hair_ready import need, load, dump, FRAME
from assemble_character import read_master, binding_record
from assembly_fixture import choose_roots, smooth
from surface_atlas import vtk_mesh


def unit(x):
    n=np.linalg.norm(x);need(n>1e-10,'zero vector');return x/n

def spherical(a,b,t):
    a=unit(a);b=unit(b);theta=math.acos(float(np.clip(a@b,-1,1)));need(theta<np.pi-1e-5,'opposite wrap directions');return unit((1-t)*a+t*b) if theta<1e-6 else (np.sin((1-t)*theta)*a+np.sin(t*theta)*b)/np.sin(theta)

def authored_groom(master,count=144,lift_m=.011,tail_clearance_m=.205,root_lift_m=.004,base_count=0):
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator,vtkGenericCell
    from vtkmodules.vtkCommonCore import reference
    _,h,b,scalp=read_master(master);need(h['scalp_revision']>=3,'expanded scalp revision required');need(32<=count<=180 and .007<=lift_m<=.03 and .18<=tail_clearance_m<=.32 and .004<=root_lift_m<=.025 and 0<=base_count<=144 and count+base_count<=240,'fixture bounds');v=np.asarray(scalp['vertices_m']);t=np.asarray(scalp['triangles']);origin=np.asarray(h['head_origin_body_m']);body=b['vertices']-origin;body=body[:,[0,2,1]];body[:,1]*=-1
    locator=vtkStaticCellLocator();mesh=vtk_mesh(body,b['triangles']);locator.SetDataSet(mesh);locator.BuildLocator();cell=vtkGenericCell();center=np.array([0.,.008,.134]);
    def shell(d,clearance):
        d=unit(d);time=reference(0.);sub=reference(0);cid=reference(0);p=[0.,0.,0.];coords=[0.,0.,0.];hit=locator.IntersectWithLine(tuple(center),tuple(center+d*.35),1e-8,time,p,coords,sub,cid,cell);need(hit,'head ray missed actual mesh');return np.asarray(p)+d*clearance
    guide=[];regions=sorted(set(h['triangle_regions']));roots=choose_roots(v,t,count)
    for j,i in enumerate(roots):
        a,b0,c=v[t[i]];r=(a+b0+c)/3;n=unit(np.cross(b0-a,c-a));d=unit(r-center);need(n@d>-.1,'non-outward root')
        x,y,z=r;side=1 if x>=0 else -1;lane=side*(.02+.48*abs(x)+.012*np.sin(j*2.399));target=unit(np.array([lane/.13,.98,-.20-.17*(j%3)/2]));theta=math.acos(float(np.clip(d@target,-1,1)));k=[r,r+n*root_lift_m+d*.002];steps=max(3,int(theta/.17))
        for a_ in np.linspace(.12,1,steps):
            ds=spherical(d,target,float(a_));clr=lift_m*(.62+.38*np.sin(a_*np.pi/2))+.002*(j%3);p=shell(ds,clr)
            if np.linalg.norm(p-k[-1])>.002:k.append(p)
        end=k[-1];# Long drape with posterior clearance; original authored style, not physics.
        w=lane*1.5+.016*np.sin(j*1.3);k.extend([[w*.95,max(end[1]+.016,.145),.075],[w*1.12,tail_clearance_m-.026,.015],[w*1.20,tail_clearance_m,-.12],[w*1.45,tail_clearance_m+.027,-.25-.065*(.5+.5*np.sin(j*1.7))]])
        k=np.asarray(k,float);p=smooth(k,42);p[0]=r
        # Width axis chosen tangent to root surface; cards/strands compiled only by companion.
        axis=np.cross(n,[0,1.,0]);axis=unit(axis if np.linalg.norm(axis)>.1 else np.cross(n,[1.,0,0]));u=np.linspace(0,1,len(p));width=.002+.024*np.sin(np.pi*u)**.6;width[-1]=.0008
        guide.append({'id':f'wrap-{j:03d}','region':h['triangle_regions'][i],'points_m':p.tolist(),'root_binding':{'kind':'scalp_barycentric','triangle':i,'barycentric':[1/3]*3,'basis':'actual expanded scalp triangle centroid; synthetic brief'},'evidence':{'status':'authored','basis':'radial scalp-wrap plus posterior drape; no observed reference','view_ids':[]},'card_profile':{'widths_m':width.tolist(),'width_axis':axis.tolist(),'uv_rect':[0,0,1,1],'cross_segments':2,'bow':0},'legacy_extensions':{}})
    # Optional separate short base clumps; same real scalp and companion compiler.
    if base_count:
        # Prefer new root faces not already assigned to the long layer.
        centers=v[t].mean(axis=1);pool=np.array([i for i in range(len(t)) if i not in set(roots)],int);sel=choose_roots(v,t[pool],base_count)
        for j,i in enumerate(pool[sel]):
            i=int(i);a,b0,c=v[t[i]];r=(a+b0+c)/3;n=unit(np.cross(b0-a,c-a));d=unit(r-center);x,y,z=r;side=1 if x>=0 else -1;target=unit(np.array([side*(.22+.20*np.sin(j*2.399)),.94,.18]));theta=math.acos(float(np.clip(d@target,-1,1)))
            # Move over scalp rather than projecting a guessed solid cap.
            endfrac=min(.9,.85/max(theta,.5));k=[r,r+n*.006+d*.002]
            for f in np.linspace(.1,endfrac,8):
                ds=spherical(d,target,float(f));p=shell(ds,.013+.003*np.sin(np.pi*f));
                if np.linalg.norm(p-k[-1])>.002:k.append(p)
            if len(k)<4:k.append(k[-1]+unit(np.cross(n,[1.,0,0]))*.012)
            p=smooth(k,28);p[0]=r;axis=np.cross(n,[0.,1.,0]);axis=unit(axis if np.linalg.norm(axis)>.1 else np.cross(n,[1.,0,0]));u=np.linspace(0,1,len(p));width=.004+.035*np.sin(np.pi*u)**.5;width[-1]=.001
            guide.append({'id':f'base-{j:03d}','region':h['triangle_regions'][i],'points_m':p.tolist(),'root_binding':{'kind':'scalp_barycentric','triangle':i,'barycentric':[1/3]*3,'basis':'actual expanded scalp triangle centroid, short base clump'},'evidence':{'status':'authored','basis':'short radial scalp wrap for synthetic coverage, no observed correspondence','view_ids':[]},'card_profile':{'widths_m':width.tolist(),'width_axis':axis.tolist(),'uv_rect':[0,0,1,1],'cross_segments':2,'bow':0},'legacy_extensions':{}})
    need(set(g['region'] for g in guide)==set(regions),'missing authored region');return {'schema_version':'0.3.0','coordinate_system':FRAME,'scope':'diagnostic','seed':34,'scalp':h['scalp'],'regions':[{'id':r,'status':'authored','basis':'expanded synthetic scalp selection'} for r in regions],'anchors':[],'guides':guide,'reference':None,'legacy_card_metadata':{'units':'m','seed':34,'triangle_budget':60000},'material_intent':{'status':'authored_intent'},'physics_intent':{'status':'not_specified'},'native_backend_status':'NOT_TESTED'}

def write_fixture(master,out,root_spread=.7,fibers=24,bundle_spread=.006,radius=.00035,**kwargs):
    need(not out.exists() and not out.resolve().is_relative_to(master.resolve()),'new output outside master required');out.mkdir(parents=True);h=load(master/'scalp/body-hair-handoff.json');ir=authored_groom(master,**kwargs);p=out/'groom.hairir.json';p.write_bytes(dump(ir));(out/'groom-binding.json').write_bytes(dump(binding_record(h,p)))
    strand={'schema_version':'0.4.0','fibers_per_guide':fibers,'subclumps':2,'samples':36,'sides':3,'radius_m':radius,'bundle_spread_m':bundle_spread,'root_spread':root_spread,'tip_clump':.3,'micro_wave_m':.00025,'parent_blend':0.,'max_triangles':2000000}
    cards={'schema_version':'0.5.0','tile_width':32,'tile_height':96,'padding':4,'atlas_width':2048,'supersample':2,'alpha_cutoff':.35,'projection_mode':'split_subclumps','segment_allocation':'uniform','lods':[{'id':'LOD0','split':2,'samples':32,'cross_segments':2,'triangle_budget':60000},{'id':'LOD1','split':1,'samples':20,'cross_segments':2,'triangle_budget':20000},{'id':'LOD2','split':1,'samples':10,'cross_segments':1,'triangle_budget':5000}]};(out/'strand-settings.json').write_bytes(dump(strand));(out/'card-settings.json').write_bytes(dump(cards));(out/'fixture-spec.json').write_bytes(dump({**kwargs,'root_spread':root_spread,'fibers':fibers,'bundle_spread':bundle_spread,'radius':radius}));return p

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--count',type=int,default=144);p.add_argument('--lift',type=float,default=.011);p.add_argument('--tail-clearance',type=float,default=.205);p.add_argument('--root-lift',type=float,default=.004);p.add_argument('--root-spread',type=float,default=.7);p.add_argument('--base-count',type=int,default=0);p.add_argument('--fibers',type=int,default=24);p.add_argument('--bundle-spread',type=float,default=.006);p.add_argument('--radius',type=float,default=.00035);a=p.parse_args();print(write_fixture(a.master,a.out,count=a.count,lift_m=a.lift,tail_clearance_m=a.tail_clearance,root_lift_m=a.root_lift,root_spread=a.root_spread,base_count=a.base_count,fibers=a.fibers,bundle_spread=a.bundle_spread,radius=a.radius))
