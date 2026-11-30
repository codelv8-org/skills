"""Narrow actual bundled fixture smoke, not a visual quality release gate."""
from pathlib import Path
import tempfile
import hair_ir as hi
import strand_cards as sc
import visual_feedback as vf
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT/'examples/native-strands';NEW=ROOT/'examples/visual-feedback'

def smoke_adaptive():
    s=hi.load(NEW/'adaptive-settings.json');s.update(tile_width=32,tile_height=64,atlas_width=256,supersample=1)
    with tempfile.TemporaryDirectory() as d:
        q=sc.execute(OLD/'fitted.hairir.json',OLD/'inputs/scalp.json',OLD/'v04',Path(d)/'cards',s)
        if [x['triangles'] for x in q['lods']]!=[840,392,168] or not all(x['glb_reimport']=='PASS' and 'adaptive_allocation' in x for x in q['lods']):raise ValueError('adaptive smoke failed')
    return 'synthetic exact-budget adaptive textured GLB reimport; engine QA untested'

def smoke_feedback():
    cfg=hi.load(NEW/'feedback-contract.json');ip=NEW/'perturbed.hairir.json';scalp=OLD/'inputs/scalp.json';masks,views=vf.validate_contract(cfg,NEW,ip,scalp);q=vf.evaluate(masks,masks,views,cfg['head_height_px'])
    if q['min_iou']!=1 or q['max_p95_head_fraction']!=0:raise ValueError('mask smoke failed')
    ir=hi.load(ip);candidate=vf.deform(ir,ir,'curtain',0,-.005,.025,.15)
    if hi.verify_bindings(candidate,scalp)['status']!='PASS':raise ValueError('deformation smoke failed')
    # Only advertise objective + bounded edit, not entire autonomous loop from this smoke.
    return 'actual reviewed synthetic mask/hash scoring and pinned region edit; render search separately tested in fixture'
