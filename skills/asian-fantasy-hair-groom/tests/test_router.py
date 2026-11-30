import json, pathlib, sys, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from backend_router import route, discover_local
from mcp_inventory import inventory

def row(name, caps, location='hosted', approved=True, version='test'):
    return {'id':name,'available':True,'approved':approved,'version':version,'location':location,'capabilities':{c:{'status':'PASS','evidence':'synthetic test'} for c in caps}}
def manifest(*rows):return {'schema_version':'0.2','backends':list(rows)}
class Router(unittest.TestCase):
    def test_priority(self):self.assertEqual(route(manifest(row('groomlab_mcp',['native_groom']),row('blender_mcp',['native_groom'])),['native_groom'])['selected'],'blender_mcp')
    def test_cli_priority(self):self.assertEqual(route(manifest(row('groomlab_mcp',['native_groom']),row('blender_cli',['native_groom'])),['native_groom'])['selected'],'blender_cli')
    def test_groomlab_fallback(self):self.assertEqual(route(manifest(row('blender_mcp',['guide_cards']),row('groomlab_mcp',['native_groom'])),['native_groom'])['selected'],'groomlab_mcp')
    def test_groomlab_cli(self):self.assertEqual(route(manifest(row('groomlab_cli',['native_groom'])),['native_groom'])['selected'],'groomlab_cli')
    def test_native_only(self):self.assertEqual(route(manifest(row('native_python',['guide_cards'])),['guide_cards'])['selected'],'native_python')
    def test_no_silent_downgrade(self):self.assertEqual(route(manifest(row('native_python',['guide_cards'])),['native_groom'])['status'],'BLOCKED')
    def test_diagnostic(self):
        x=route(manifest(row('native_python',['guide_cards'])),['native_groom'],allow_diagnostic=True);self.assertEqual((x['status'],x['selected'],x['diagnostic_backend']),('BLOCKED_WITH_DIAGNOSTIC','plan_only','native_python'))
    def test_native_never_fake_groom(self):self.assertEqual(route(manifest(row('native_python',['native_groom'])),['native_groom'])['status'],'BLOCKED')
    def test_groomlab_not_blend(self):self.assertEqual(route(manifest(row('groomlab_cli',['blend_export'])),['blend_export'])['status'],'BLOCKED')
    def test_local_requires_optin(self):
        m=manifest(row('blender_mcp',['native_groom'],location='local'));self.assertEqual(route(m,['native_groom'])['status'],'BLOCKED');self.assertEqual(route(m,['native_groom'],'allow_local')['status'],'ROUTED')
    def test_unknown_compute(self):self.assertEqual(route(manifest(row('blender_cli',['native_groom'],location='unknown')),['native_groom'],'allow_local')['status'],'BLOCKED')
    def test_missing_approval(self):self.assertEqual(route(manifest(row('groomlab_mcp',['native_groom'],approved=False)),['native_groom'])['status'],'BLOCKED')
    def test_version_missing(self):self.assertEqual(route(manifest(row('blender_mcp',['native_groom'],version=None)),['native_groom'])['status'],'BLOCKED')
    def test_evidence_required(self):
        b=row('blender_mcp',['native_groom']);b['capabilities']['native_groom']['evidence']='';self.assertEqual(route(manifest(b),['native_groom'])['status'],'BLOCKED')
    def test_docs_not_pass(self):
        b=row('blender_mcp',['native_groom']);b['capabilities']['native_groom']['status']='DOCUMENTED';self.assertEqual(route(manifest(b),['native_groom'])['status'],'BLOCKED')
    def test_all_capabilities_one_backend(self):self.assertEqual(route(manifest(row('blender_cli',['native_groom']),row('groomlab_cli',['atlas_bake'])),['native_groom','atlas_bake'])['status'],'BLOCKED')
    def test_duplicate_rejected(self):
        b=row('blender_cli',['native_groom']);self.assertRaises(ValueError,route,manifest(b,b),['native_groom'])
    def test_unknown_request(self):self.assertRaises(ValueError,route,manifest(),['made_up'])
    def test_actual_native_smoke(self):self.assertEqual(route(discover_local('hosted'),['guide_cards'])['status'],'ROUTED')
class MCP(unittest.TestCase):
    def test_inventory_pagination(self):
        script='''import json,sys\nfor line in sys.stdin:\n m=json.loads(line); method=m['method']\n if method=='initialize': r={'protocolVersion':'2025-06-18','serverInfo':{'name':'mock','version':'0'},'capabilities':{'tools':{}}}\n elif method=='notifications/initialized': continue\n elif method=='tools/list':\n  r={'tools':[{'name':'second' if m['params'].get('cursor') else 'first','inputSchema':{'type':'object'}}]}\n  if not m['params'].get('cursor'):r['nextCursor']='p2'\n else: raise RuntimeError('unexpected mutation')\n print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':r}),flush=True)\n'''
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'mock.py';p.write_text(script);r=inventory([sys.executable,str(p)],3)
        self.assertEqual([t['name'] for t in r['tools']],['first','second']);self.assertFalse(r['capabilities_verified'])
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'mock.py';p.write_text('import time;time.sleep(5)');self.assertRaises(TimeoutError,inventory,[sys.executable,str(p)],.1)
    def test_absolute_executable(self):self.assertRaises(ValueError,inventory,['python'])
