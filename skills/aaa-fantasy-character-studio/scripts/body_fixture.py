"""CPU-only synthetic body/scalp integration fixture, not a production character.
All surfaces are original analytic ring meshes. No external assets or packages.
"""
import argparse, hashlib, json, math, platform, subprocess, sys, time
from pathlib import Path
from hair_ready import dump, export, verify, FRAME, AXES, sha
from native_mesh import compile_ir
from render_clay import read_native, render, png
from inspect_glb import inspect
from verify_export import compare

def rings_mesh(id, rings, top, bottom, joint, n=40):
    # Each ring is a list of points, ordered around +Y; no duplicated seam vertex.
    pos=[top]+[p for ring in rings for p in ring]+[bottom]; faces=[]
    for i in range(n): faces.append([0,1+(i+1)%n,1+i])
    for r in range(len(rings)-1):
        a=1+r*n; b=a+n
        for i in range(n):
            j=(i+1)%n; faces.extend([[a+i,a+j,b+j],[a+i,b+j,b+i]])
    end=len(pos)-1; a=end-n
    for i in range(n): faces.append([end,a+i,a+(i+1)%n])
    # Diagnostic planar UV only. No general body UV certification.
    uv=[[.5+.22*p[0],max(0,min(1,p[1]/2))] for p in pos]
    return {'id':id,'kind':'mesh','material':'clay','positions':pos,'faces':faces,'uv':uv,'weights':[{joint:1} for _ in pos]}

def section(x,y,z,rx,rz,n,facial=False):
    row=[]
    for i in range(n):
        a=2*math.pi*i/n; c=math.cos(a); s=math.sin(a); xx=x+rx*c; zz=z+rz*s
        # Mild authored stylization, front-only nose and chin; no reference likeness.
        if facial and s>0:
            zz+=.023*math.exp(-((y-1.672)/.025)**2)*math.exp(-(c/.24)**2)*s
            zz-=.007*math.exp(-((y-1.711)/.015)**2)*math.exp(-((abs(c)-.43)/.25)**2)*s
            zz+=.007*math.exp(-((y-1.62)/.028)**2)*math.exp(-(c/.42)**2)*s
        row.append([round(xx,9),round(y,9),round(zz,9)])
    return row

def make_fixture(n=40):
    # Deliberately distinct mesh modules; overlaps at joins are expected in this fixture.
    head_rings=[(1.827,.035,.039),(1.815,.063,.067),(1.795,.083,.085),(1.772,.093,.094),(1.746,.097,.097),(1.72,.093,.094),(1.695,.087,.086),(1.67,.081,.079),(1.645,.072,.073),(1.624,.055,.065),(1.605,.032,.044)]
    head=rings_mesh('head',[section(0,y,0,rx,rz,n,True) for y,rx,rz in head_rings],[0,1.833,0],[0,1.596,.005],'head',n)
    # Torso / pelvis / neck, diagnostic proportions.
    torso_specs=[(1.605,.055,.052),(1.55,.065,.059),(1.51,.10,.065),(1.47,.202,.086),(1.41,.205,.099),(1.33,.175,.105),(1.23,.136,.089),(1.13,.121,.083),(1.03,.143,.096),(.96,.167,.101),(.89,.139,.091),(.86,.101,.067)]
    torso=rings_mesh('torso',[section(0,y,0,rx,rz,n) for y,rx,rz in torso_specs],[0,1.616,0],[0,.845,0],'root',n)
    parts=[head,torso]
    joints=[{'id':'root','translation':[0,0,0]},{'id':'head','parent':'root','translation':[0,1.62,0]}]
    for sign,label in [(1,'L'),(-1,'R')]:
        arm_specs=[(.18,1.45,.066,.063),(.23,1.405,.061,.056),(.285,1.32,.056,.052),(.33,1.235,.047,.045),(.37,1.16,.045,.042),(.415,1.085,.036,.035),(.46,1.01,.027,.029),(.483,.97,.035,.027),(.50,.92,.030,.023)]
        arm=rings_mesh('arm_'+label,[section(sign*x,y,0,rx,rz,n) for x,y,rx,rz in arm_specs],[sign*.17,1.48,0],[sign*.51,.887,0],'root',n)
        leg_specs=[(.086,.955,.095,.092,0),(.09,.88,.092,.094,0),(.103,.77,.078,.078,0),(.107,.66,.064,.064,0),(.11,.55,.052,.055,0),(.115,.45,.049,.055,0),(.118,.34,.056,.058,-.005),(.12,.23,.046,.045,0),(.123,.13,.033,.036,.006),(.124,.085,.044,.075,.032),(.125,.045,.046,.095,.046)]
        leg=rings_mesh('leg_'+label,[section(sign*x,y,z,rx,rz,n) for x,y,rx,rz,z in leg_specs],[sign*.083,.985,0],[sign*.125,.02,.046],'root',n)
        parts.extend([arm,leg])
    ir={'version':1,'axes':AXES,'purpose':'synthetic A-pose diagnostic, no anatomical or runtime certification','materials':[{'id':'clay','base_color':[.62,.64,.68,1],'roughness':.8}],'joints':joints,'parts':parts}
    # First five crown rings. UV radial chart on the exact cap, not an automatic semantic segmentation.
    count=n+4*2*n; scalp_faces=list(range(count)); source_ids=sorted({v for i in scalp_faces for v in head['faces'][i]})
    uv={'0':[.5,.5]}
    for v in source_ids[1:]:
        ring=(v-1)//n+1; angle=2*math.pi*((v-1)%n)/n;rad=.46*ring/5
        uv[str(v)]=[.5+rad*math.cos(angle),.5+rad*math.sin(angle)]
    regions={}
    for i in scalp_faces:
        f=head['faces'][i]; center=[sum(head['positions'][v][j] for v in f)/3 for j in range(3)]
        x,y,z=center
        regions[str(i)]='crown' if y>1.80 else ('frontal' if z>.035 else 'occipital' if z<-.035 else 'temporal_left' if x>.035 else 'temporal_right' if x<-.035 else 'superior')
    selection={'schema_version':'1.0.0','source_sha256':sha(dump(ir)),'reviewed':True,'basis':'Authored synthetic crown cap faces; not a real anatomical hairline.','mode':'hair-ready','anatomical_left_axis':'positive_x','pose':'A_POSE','scope':'diagnostic','character_id':'synthetic-body-001','scalp_revision':1,'part_roles':{p['id']:('head' if p['id']=='head' else 'body') for p in parts},'head_part':'head','head_joint':'head','scalp_faces':scalp_faces,'face_regions':regions,'attachment_uv_by_source_vertex':uv}
    return ir,selection

def binding_probe(scalp,handoff):
    # Diagnostic attachment test only, not a groom or hair output.
    guides=[]; verts=scalp['vertices_m']; faces=scalp['triangles']; regions=sorted(set(handoff['triangle_regions']))
    for i in range(0,len(faces),max(1,len(faces)//12)):
        f=faces[i]; p=[sum(verts[v][j] for v in f)/3 for j in range(3)]; tip=[p[0],p[1],p[2]+.01]
        guides.append({'id':f'probe-{i}','region':handoff['triangle_regions'][i],'points_m':[p,tip],'root_binding':{'kind':'scalp_barycentric','basis':'synthetic test point at exact triangle centroid','triangle':i,'barycentric':[1/3]*3},'evidence':{'status':'authored','basis':'diagnostic only','view_ids':[]},'card_profile':{},'legacy_extensions':{}})
    return {'schema_version':'0.3.0','coordinate_system':FRAME,'scope':'diagnostic','seed':0,'scalp':handoff['scalp'],'regions':[{'id':r,'status':'authored','basis':'synthetic crown selection'} for r in regions],'anchors':[],'guides':guides,'reference':None,'legacy_card_metadata':{'units':'m'},'material_intent':{'status':'not_specified'},'physics_intent':{'status':'not_specified'},'native_backend_status':'NOT_TESTED'}

def run(out, hair_skill=None, runtime="UNVERIFIED_CPU"):
    started=time.perf_counter();out.mkdir(parents=True,exist_ok=False);ir,sel=make_fixture(); source=out/'body.meshir.json';source.write_bytes(dump(ir));selection=out/'scalp-selection.json';selection.write_bytes(dump(sel));h=export(source,selection,out/'scalp');verify(source,selection,out/'scalp')
    raw,compiler=compile_ir(ir,out);(out/'body.glb').write_bytes(raw);(out/'compiler.json').write_bytes(dump(compiler));decoded=inspect(out/'body.glb',True);(out/'inspect.json').write_bytes(dump(decoded))
    parts=read_native(out/'body.glb'); views={};center=(0,.93,0);scale=230;size=512
    for name,d in [('front',(0,0,1)),('side',(1,0,0)),('back',(0,0,-1)),('three_quarter',(1,.12,1))]:
        img,pixels=render(parts,d,center,scale,size);png(out/(name+'.png'),size,size,img);views[name]={'direction':d,'covered_pixels':pixels}
    # Actual head/scalp GLB triangle geometry in same head-local space, separately visualized.
    scalp=json.loads((out/'scalp/scalp.json').read_bytes()); transformed=[(x,h['head_origin_body_m'][1]+z,-y) for x,y,z in scalp['vertices_m']];img,px=render([(transformed,scalp['triangles'])],(1,.35,1),(0,1.74,0),2000,512);png(out/'scalp-clay.png',512,512,img)
    probe=binding_probe(scalp,h);(out/'binding-probe.hairir.json').write_bytes(dump(probe));cross={'status':'NOT_TESTED','reason':'companion validator not supplied'}
    if hair_skill:
        script=hair_skill/'scripts/hair_ir.py';schema=hair_skill/'templates/hairir.schema.json';report=out/'companion-root-check.json'
        p=subprocess.run([sys.executable,str(script),'verify-bindings',str(out/'binding-probe.hairir.json'),str(out/'scalp/scalp.json'),'--output',str(report)],capture_output=True,text=True,timeout=30)
        if p.returncode!=0 or not report.is_file(): raise RuntimeError('companion check failed: '+p.stderr)
        cross=json.loads(report.read_bytes());cross['validator_sha256']=sha(script.read_bytes());cross['schema_sha256']=sha(schema.read_bytes())
        if cross['status']!='PASS': raise RuntimeError('companion root check did not pass')
        # Explicit negative: perturb a copy without changing scalp hash.
        bad=json.loads(dump(probe));bad['guides'][0]['points_m'][0][0]+=.001;bp=out/'negative-probe.json';bp.write_bytes(dump(bad));br=out/'negative-root-check.json';p=subprocess.run([sys.executable,str(script),'verify-bindings',str(bp),str(out/'scalp/scalp.json'),'--output',str(br)],capture_output=True,text=True,timeout=30);cross['one_mm_shift_rejected']=p.returncode==1 and json.loads(br.read_bytes())['status']=='FAIL'
        if not cross['one_mm_shift_rejected']:raise RuntimeError('negative binding test failed')
    surface=compare(source,selection,out/'scalp',out/'body.glb');(out/'export-surface-check.json').write_bytes(dump(surface))
    qa={'status':'DIAGNOSTIC_ONLY','skill_version':'3.0.0-alpha','scope':'synthetic body plus crown cap; not human anatomical or hair-quality benchmark','runtime_assertion':runtime,'runtime_attested':False,'provider_free_entitlement':'UNVERIFIED','external_paid_tool_calls':0,'export_surface':surface,'python':platform.python_version(),'dependencies':'Python standard library; optional companion HairIR validator','additional_cost_usd':0,'duration_s':round(time.perf_counter()-started,3),'compiler':compiler,'scalp':h['scalp'],'scalp_qa':h['qa'],'companion':cross,'views':views,'render':{'resolution':size,'center_m':center,'pixels_per_meter':scale},'production_anatomy':'NOT_TESTED','general_body_uv':'NOT_TESTED','motion_collision':'NOT_TESTED','independent_agent':'NOT_TESTED','matched_version_comparison':'NOT_TESTED','limitations':['Analytic mesh modules intersect at joints; diagnostic head lacks detailed ears, eyes, mouth, hands and feet.','Head only rigid attachment; no full deformation validation.','No PBR bake, full hairline, hair groom, Blender or FBX.','Cost refers to no additional billed tool/API used by this run; existing platform access not included.']}
    (out/'qa.json').write_bytes(dump(qa));print(json.dumps({'triangles':compiler['triangles'],'vertices':compiler['vertices'],'scalp_triangles':h['scalp']['triangle_count'],'root_status':cross['status'],'duration_s':qa['duration_s']},indent=2));return qa
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--hair-skill',type=Path);p.add_argument('--runtime',default='UNVERIFIED_CPU');a=p.parse_args();run(a.out,a.hair_skill,a.runtime)
