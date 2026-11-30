"""Actual narrow capability smoke tests against bundled synthetic v0.4 fixture."""
from pathlib import Path
import tempfile
import hair_ir as hi

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'examples/native-strands'
NEW=ROOT/'examples/game-lod'
IP=OLD/'fitted.hairir.json';SCALP=OLD/'inputs/scalp.json';MASTER=OLD/'v04'

def smoke_cards():
    import strand_cards as sc
    s=hi.load(ROOT/'templates/card-lod-settings.example.json');s.update(tile_width=32,tile_height=64,atlas_width=256,supersample=1)
    with tempfile.TemporaryDirectory() as folder:
        q=sc.execute(IP,SCALP,MASTER,Path(folder)/'cards',s)
        if [x['triangles'] for x in q['lods']] != [840,392,168] or not all(x['glb_reimport']=='PASS' and x['embedded_normal_mr_exact'] for x in q['lods']):raise ValueError('card/atlas smoke failed')
        return 'bundled synthetic strand fixture: projected swatches, three textured GLB LODs reimport exactly; no engine certification'

def smoke_physics():
    import guide_physics as gp
    s=hi.load(ROOT/'templates/guide-physics-settings.example.json');s['steps']=5
    _,_,q=gp.simulate(hi.load(IP),SCALP,s)
    if q['status']!='PASS_PROXY_ONLY' or q['max_pin_error_m']!=0:raise ValueError('proxy smoke failed')
    return 'bundled synthetic guide proxy: five steps, zero pin drift; not dense hair simulation'

def smoke_root():
    import root_repair as rr
    _,q=rr.apply(hi.load(IP),SCALP,hi.load(NEW/'reviewed-root-patch.json'))
    if q['status']!='PASS_BINDING_ONLY':raise ValueError('reviewed root smoke failed')
    return 'bundled reviewed root patch: verified barycentric binding; visual repair unverified'
