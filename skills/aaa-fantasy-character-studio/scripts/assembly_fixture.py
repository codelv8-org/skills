"""Authored companion HairIR diagnostic benchmark on exact v3.2 crown.
No automatic hairstyle generation or full hairline inference. Run actual companion compiler.
"""
import argparse,json,math,sys
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from hair_ready import need,load,dump,FRAME
from assemble_character import binding_record


def choose_roots(v,t,count):
    p=v[t].mean(axis=1);select=[int(np.argmax(p[:,2]))];d=np.linalg.norm(p-p[select[0]],axis=1)
    for _ in range(count-1):
        i=int(np.argmax(d));select.append(i);d=np.minimum(d,np.linalg.norm(p-p[i],axis=1))
    return select

def smooth(knots,n):
    k=np.array(knots,float);u=np.concatenate(([0.],np.cumsum(np.linalg.norm(np.diff(k,axis=0),axis=1))));need(np.all(np.diff(u)>1e-8),'duplicate knots');x=np.linspace(0,u[-1],n);p=PchipInterpolator(u,k,axis=0)(x);p[0]=k[0];p[-1]=k[-1];return p

def groom(master,style,baseline=False):
    s=load(master/'scalp/scalp.json');h=load(master/'scalp/body-hair-handoff.json');v=np.array(s['vertices_m']);t=np.array(s['triangles']);regions=sorted(set(h['triangle_regions']));g=[];anchors=[]
    roots=choose_roots(v,t,112 if style=='compact' else 128);center=np.array([0.,.006,.13]);anchor=np.array([0.,.061,.255])
    for j,i in enumerate(roots):
        a,b,c=v[t[i]];r=(a+b+c)/3;n=np.cross(b-a,c-a);n/=np.linalg.norm(n);need(np.dot(n,r-center)>0,'scalp normals not outward');x,y,z=r;lift=r+n*.009
        # Swept crown locks are spaced by root distribution, not guessed full scalp coverage.
        if style=='compact':
            lane=(x*.68,.055+max(y,0)*.32,max(z+.029,.232));end=anchor+np.array([.013*math.sin(j*2.4),.012*math.cos(j*2.4),.007*math.sin(j*.7)])
            if j==0:end=anchor
            k=[r,lift,lane,end] if baseline else [r,lift,(x*1.04,y,.242),lane,end];num=23
        else:
            # Two separate posterior flowing layers; tail clearance is intentionally
            # reduced for the adverse trial to exercise collision rejection.
            lane=x*1.12+.012*math.sin(j*2.4);back=(.151 if baseline else .183) if style=='flowing' else .083
            k=[r,lift,(x*1.13,.078+max(y,0)*.15,max(z+.027,.234)),(lane,.118,.151),(lane*1.16,back,.018),(lane*1.35,back+.025,-.145),(lane*1.25,back+.047,-.30-.04*math.sin(j*1.7))];num=29
            if style=='flowing' and not baseline:k.insert(2,(x*1.04,y,.242))
        p=smooth(k,num);u=np.linspace(0,1,num);wid=(.0028+.021*np.sin(np.pi*u)**.65)*(1-.65*u)+.0005;wid[-1]=.001
        if style=='flowing' and not baseline:wid[0]=.0008
        # Choose width orientation tangent to scalp at the root; exact zero bow center.
        axis=np.cross(n,[0.,1.,0.]);
        if np.linalg.norm(axis)<.1:axis=np.cross(n,[1.,0.,0.])
        axis/=np.linalg.norm(axis)
        g.append({'id':f'lock-{j:03d}','region':h['triangle_regions'][i],'points_m':p.tolist(),'root_binding':{'kind':'scalp_barycentric','triangle':i,'barycentric':[1/3]*3,'basis':'exact reviewed crown triangle centroid; synthetic style'},'evidence':{'status':'authored','basis':'original analytic swept lock; no reference correspondence','view_ids':[]},'card_profile':{'widths_m':wid.tolist(),'width_axis':axis.tolist(),'uv_rect':[0,0,1,1],'cross_segments':2,'bow':0},'legacy_extensions':{}})
    if style=='compact':
        # A compact tied bun/short loop downstream of a verified upstream guide.
        anchors=[{'id':'crown-tie','kind':'tie','position_m':anchor.tolist(),'basis':'authored downstream tie, upstream lock-000 ends here'}];regions.append('tied_loop')
        for j in range(18):
            a=j*2*np.pi/18;dx=.032*np.cos(a);dy=.026*np.sin(a);k=[anchor,anchor+np.array([dx*.6,dy*.6,.024]),anchor+np.array([dx,dy,.044]),anchor+np.array([dx*.6,dy*.8,.058]),anchor+np.array([dx*.12,.022+dy*.18,.037])];p=smooth(k,17);u=np.linspace(0,1,len(p));w=(.0015+.017*np.sin(np.pi*u)**.7);w[-1]=.001
            g.append({'id':f'tied-{j:02d}','region':'tied_loop','clump_parent':'lock-000','points_m':p.tolist(),'root_binding':{'kind':'tie','anchor_id':'crown-tie','basis':'exact authored tie and parent endpoint'},'evidence':{'status':'authored','basis':'original diagnostic tied loop','view_ids':[]},'card_profile':{'widths_m':w.tolist(),'width_axis':[1,0,0],'uv_rect':[0,0,1,1],'cross_segments':2,'bow':0},'legacy_extensions':{}})
    return {'schema_version':'0.3.0','coordinate_system':FRAME,'scope':'diagnostic','seed':33,'scalp':h['scalp'],'regions':[{'id':r,'status':'authored','basis':'existing reviewed synthetic crown region or authored tie'} for r in regions],'anchors':anchors,'guides':g,'reference':None,'legacy_card_metadata':{'units':'m','seed':33,'triangle_budget':60000},'material_intent':{'status':'authored_intent'},'physics_intent':{'status':'not_specified'},'native_backend_status':'NOT_TESTED'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('master',type=Path);p.add_argument('out',type=Path);p.add_argument('--style',choices=['compact','flowing','adverse'],required=True);p.add_argument('--baseline',action='store_true');a=p.parse_args();need(not a.out.exists(),'output exists');binding=a.out.with_suffix('.binding.json');need(not binding.exists() and not a.out.resolve().is_relative_to(a.master.resolve()),'binding exists or output inside master');a.out.write_bytes(dump(groom(a.master,a.style,a.baseline)));binding.write_bytes(dump(binding_record(load(a.master/'scalp/body-hair-handoff.json'),a.out)));print(a.out)
if __name__=='__main__':main()
