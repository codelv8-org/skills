"""Fail-closed, deterministic routing. Discovery is not a capability smoke test."""
import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from card_core import compile_mesh

ORDER = ('blender_mcp', 'blender_cli', 'groomlab_mcp', 'groomlab_cli', 'native_python')
FEEDBACK_CAPS = {'adaptive_card_lods','bounded_mask_refinement'}
GAME_CAPS = FEEDBACK_CAPS | {'projected_strand_atlas', 'strand_card_lods', 'guide_proxy_dynamics', 'reviewed_root_patch'}
CAPS = GAME_CAPS | {'guide_cards', 'native_groom', 'scalp_attachment', 'atlas_bake', 'dynamics', 'blend_export', 'groom_export', 'glb_export', 'visual_review', 'strand_geometry', 'strand_glb_export'}
SUPPORTED = {
    'blender_mcp': CAPS - GAME_CAPS - {'groom_export','strand_geometry','strand_glb_export'}, 'blender_cli': CAPS - GAME_CAPS - {'groom_export','strand_geometry','strand_glb_export'},
    'groomlab_mcp': CAPS - GAME_CAPS - {'blend_export','strand_geometry','strand_glb_export'}, 'groomlab_cli': CAPS - GAME_CAPS - {'blend_export','strand_geometry','strand_glb_export'},
    'native_python': GAME_CAPS | {'guide_cards','strand_geometry','strand_glb_export'},
}
POLICIES = {'hosted_only', 'allow_local'}

def discover_local(location='unknown'):
    """No installation, subprocess launches, network calls or asset access."""
    if location not in {'hosted','local','unknown'}: raise ValueError('invalid location')
    rows = []
    for name, exe in [('blender_cli','blender'),('groomlab_cli','groomlab-cli')]:
        found = shutil.which(exe)
        rows.append({'id':name,'location':location,'available':bool(found), 'version':None,
                     'approved':False,'capabilities':{},'discovery': 'PATH only' if found else 'not found'})
    for name in ('blender_mcp','groomlab_mcp'):
        rows.append({'id':name,'location':'unknown','available':False,'version':None,'approved':False,
                     'capabilities':{},'discovery':'agent must supply live inventory and smoke evidence'})
    try:
        sample = {'units':'m','guides':[{'id':'smoke','region':'test','points':[[0,0,0],[0,0,.1]],'widths_m':[.01,.005],'uv_rect':[0,0,1,1]}]}
        mesh=compile_mesh(sample)
        assert len(mesh['triangles'])==4
        caps={'guide_cards':{'status':'PASS','evidence':'in-process smoke: four triangles'}}
    except Exception as exc:
        caps={'guide_cards':{'status':'FAIL','evidence':type(exc).__name__}}
    try:
        from native_strands import smoke
        evidence=smoke()
        for k in ('strand_geometry','strand_glb_export'):caps[k]={'status':'PASS','evidence':evidence}
    except Exception as exc:
        for k in ('strand_geometry','strand_glb_export'):caps[k]={'status':'FAIL','evidence':type(exc).__name__}
    # Narrow hosted capabilities: execute bundled synthetic fixtures, not a DCC certification.
    try:
        from game_smoke import smoke_cards
        evidence=smoke_cards()
        for k in ('projected_strand_atlas','strand_card_lods'):caps[k]={'status':'PASS','evidence':evidence}
    except Exception as exc:
        for k in ('projected_strand_atlas','strand_card_lods'):caps[k]={'status':'FAIL','evidence':type(exc).__name__}
    try:
        from game_smoke import smoke_physics
        caps['guide_proxy_dynamics']={'status':'PASS','evidence':smoke_physics()}
    except Exception as exc:
        caps['guide_proxy_dynamics']={'status':'FAIL','evidence':type(exc).__name__}
    try:
        from game_smoke import smoke_root
        caps['reviewed_root_patch']={'status':'PASS','evidence':smoke_root()}
    except Exception as exc:
        caps['reviewed_root_patch']={'status':'FAIL','evidence':type(exc).__name__}
    for name,fn in [('adaptive_card_lods','smoke_adaptive'),('bounded_mask_refinement','smoke_feedback')]:
        try:
            import feedback_smoke
            caps[name]={'status':'PASS','evidence':getattr(feedback_smoke,fn)()}
        except Exception as exc:
            caps[name]={'status':'FAIL','evidence':type(exc).__name__}
    rows.append({'id':'native_python','location':location,'available':True,'approved':True,
                 'version':platform.python_version(),'capabilities':caps,'discovery':'bundled compiler'})
    return {'schema_version':'0.2','evidence_scope':'runtime discovery; external capabilities require real smoke tests','backends':rows}

def route(manifest, required, policy='hosted_only', allow_diagnostic=False):
    """Require all requested capabilities on a single backend; never silently downgrade.
    Evidence records are assertions from the caller, not independently authenticated.
    """
    if policy not in POLICIES: raise ValueError('unknown resource policy')
    if not required or not set(required)<=CAPS: raise ValueError('unknown or empty required capabilities')
    if manifest.get('schema_version')!='0.2': raise ValueError('wrong manifest schema')
    rows={}
    for b in manifest['backends']:
        name=b['id']
        if name not in ORDER or name in rows: raise ValueError('unknown or duplicate backend')
        rows[name]=b
    decisions=[]; eligible=[]
    for name in ORDER:
        b=rows.get(name,{})
        reason=[]
        if b.get('available') is not True: reason.append('not connected or executable unavailable')
        if b.get('approved') is not True: reason.append('backend/license/source not approved')
        if not isinstance(b.get('version'),str) or not b['version'].strip(): reason.append('exact version not recorded')
        location=b.get('location')
        if location not in ('hosted','local') or (policy=='hosted_only' and location!='hosted'): reason.append('compute location not permitted or unknown')
        caps=b.get('capabilities',{})
        missing=sorted(c for c in set(required) if c not in SUPPORTED[name] or caps.get(c,{}).get('status')!='PASS' or not isinstance(caps.get(c,{}).get('evidence'),str) or not caps[c]['evidence'].strip())
        if missing: reason.append('missing verified capabilities: '+', '.join(missing))
        decisions.append({'backend':name,'eligible':not reason,'reasons':reason})
        if not reason: eligible.append(name)
    if eligible:
        selected=eligible[0]; status='ROUTED'; diagnostic=None
    else:
        selected='plan_only'; status='BLOCKED'; diagnostic=None
        if allow_diagnostic and set(required) != {'guide_cards'}:
            candidate=route(manifest,['guide_cards'],policy,False)
            if candidate['status']=='ROUTED': diagnostic=candidate['selected']; status='BLOCKED_WITH_DIAGNOSTIC'
    return {'status':status,'selected':selected,'diagnostic_backend':diagnostic,'required':sorted(set(required)),
            'resource_policy':policy,'decisions':decisions,'note':'Routing is not delivery or production QA; verify exact outputs separately.'}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--manifest',type=Path); p.add_argument('--location',choices=['hosted','local','unknown'],default='unknown'); p.add_argument('--policy',choices=sorted(POLICIES),default='hosted_only'); p.add_argument('--require',nargs='+',choices=sorted(CAPS)); p.add_argument('--allow-diagnostic',action='store_true'); a=p.parse_args()
    m=json.loads(a.manifest.read_text()) if a.manifest else discover_local(a.location)
    result=route(m,a.require,a.policy,a.allow_diagnostic) if a.require else m
    print(json.dumps(result,indent=2)); return 2 if result.get('status','').startswith('BLOCKED') else 0
if __name__=='__main__': sys.exit(main())
