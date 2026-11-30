"""Actual synthetic ribbon-geometry fixture, not Blender or a reference-matched groom.
Requires NumPy, Matplotlib and Pillow. Creates four mesh projections.
"""
import argparse, json, math, pathlib, platform, sys, time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from card_core import write_outputs

def make_fixture(seed=37):
    rng=np.random.default_rng(seed); guides=[]
    # Synthetic ellipsoid scalp: x left-right, y back positive, z up. Meters.
    a,b,c=.085,.10,.115
    for side in [-1,1]:
        for i in range(7):
            # Deliberately authored section of back curtain. Not a full hairstyle.
            theta=.42+.16*i; phi=(.34+.13*i)*side
            root=np.array([a*np.sin(theta)*np.sin(phi),b*np.sin(theta)*np.cos(phi),c*np.cos(theta)])
            L=.27+.045*rng.random(); phase=rng.uniform(-.6,.6); pts=[]; widths=[]
            for t in np.linspace(0,1,19):
                pts.append((root+np.array([side*(.022*t+.009*np.sin(2*math.pi*t+phase)*t),.065*math.sin(math.pi*t/2)+.013*t*t,-L*t+.015*math.sin(math.pi*t)])).tolist())
                widths.append(float((.019+.007*rng.random())*(.25+.75*math.sin(math.pi*(.13+.87*t)))+.0007))
            guides.append({'id':f'curtain_{side}_{i}','region':'occipital','points':pts,'widths_m':widths,'width_axis':[1,0,0],'uv_rect':[0.04,0.04,.46,.96],'cross_segments':2,'bow':.18})
    return {'schema_version':'0.1','units':'m','seed':seed,'triangle_budget':1600,'guides':guides,'fixture_scope':'synthetic partial back curtain on ellipsoid, not hairline or full hairstyle'}

def render(mesh,out):
    v=np.asarray(mesh['vertices']); faces=np.asarray(mesh['triangles']); tris=v[faces]; n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); n/=np.linalg.norm(n,axis=1)[:,None]
    fig,axs=plt.subplots(1,4,figsize=(13,5),facecolor='#101724')
    for ax,(label,view) in zip(axs,[('FRONT',[0,-1,0]),('SIDE',[1,0,0]),('BACK',[0,1,0]),('3/4',[.7,.7,.15])]):
        view=np.array(view,dtype=float); view/=np.linalg.norm(view); right=np.cross([0,0,1],view); right/=np.linalg.norm(right); up=np.cross(view,right)
        xy=np.stack([tris@right,tris@up],axis=-1); depth=np.mean(tris@view,axis=1); order=np.argsort(depth)
        light=np.abs(n@np.array([.3,.8,.52])); light=.35+.65*light
        col=light[:,None]*np.array([[.63,.73,.88]])
        ax.add_collection(PolyCollection(xy[order],facecolors=col[order],edgecolors='#53667f',linewidths=.20))
        # head outline as dashed reference, not a rendered mesh
        if label=='SIDE': h=.10
        elif label=='3/4': h=.094
        else: h=.085
        t=np.linspace(0,2*np.pi,150); ax.plot(h*np.cos(t),.115*np.sin(t),ls='--',lw=.8,color='#68768c',alpha=.65)
        ax.set_xlim(-.15,.15); ax.set_ylim(-.30,.17); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(label,color='#e1e8f0',fontsize=12,pad=12)
    fig.suptitle('SYNTHETIC GUIDE-TO-RIBBON FIXTURE | actual mesh projection',color='#f0f5ff',fontsize=16,y=.96)
    fig.text(.5,.045,'Opaque card geometry only  |  not Blender, not a complete groom, not a reference-match result',color='#b0bed1',ha='center',fontsize=10)
    fig.savefig(out,dpi=150,bbox_inches='tight',facecolor=fig.get_facecolor()); plt.close(fig)

def main(out):
    start=time.perf_counter(); out=pathlib.Path(out); out.mkdir(parents=True,exist_ok=True); data=make_fixture(); (out/'guides.json').write_text(json.dumps(data,indent=2)); report=write_outputs(data,out); mesh=json.loads((out/'card_mesh.json').read_text()); render(mesh,out/'preview.png')
    try:
        import trimesh
        obj=trimesh.load(out/'cards.obj',force='mesh',process=False)
        report['obj_reimport']={'vertices':len(obj.vertices),'triangles':len(obj.faces),'status':'PASS' if len(obj.faces)==report['triangles'] else 'FAIL','tool':'trimesh'}
        # Export geometry only, no shader/atlas or game certification.
        (out/'cards.glb').write_bytes(obj.export(file_type='glb')); glb=trimesh.load(out/'cards.glb',force='mesh',process=False)
        report['glb_reimport']={'vertices':len(glb.vertices),'triangles':len(glb.faces),'status':'PASS' if len(glb.faces)==report['triangles'] else 'FAIL','tool':'trimesh','material':'not certified'}
    except ImportError: report['glb_reimport']={'status':'NOT_TESTED','reason':'trimesh unavailable'}
    report.update({'skill_version':'0.2.0','mode':'AI Chat hosted Python','environment':{'python':sys.version.split()[0],'platform':platform.platform(),'numpy':np.__version__,'matplotlib':matplotlib.__version__,'blender':'UNAVAILABLE'},'seed':data['seed'],'elapsed_seconds':round(time.perf_counter()-start,3),'release_status':'ALPHA','renders':['preview.png'],'gates':{'G0_Blender':'BLOCKED','G1_reference':'NOT_TESTED','G2_groom':'NOT_TESTED','G3_ribbon_geometry':report['status'],'G3_atlas':'NOT_TESTED','G4_Blender_engine':'NOT_TESTED','independent_AI_Agent':'NOT_TESTED'}})
    (out/'qa_evidence.json').write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');main(p.parse_args().output)
