"""Approved hosted GroomLab CLI/MCP fallback smoke using exact prior guide points.
Not an independent Agent, automatic hairstyle, or equivalent native master.
"""
import argparse, base64, hashlib, json, os, subprocess
from pathlib import Path
import numpy as np
from PIL import Image
import hair_ir as hi

PIN='4e5d38b69de23efebe858c45c13358ff9105b26f'
SCALP_SHA='dce6eb734011a60de61839163e671412318594fb5035b5621a4a0e9770ae49ef'
CURVE_SHA='ebc79bb1a6e5d323c3a242e89fcd058f6da6b568b9825f1025afd97d79dc4c12'
BIND_SHA='f54cd1a7bd43750df507ef3decf57fb3264aea870b97e620f33df5f8a0eed256'

def require(ok,msg):
    if not ok:raise ValueError(msg)

def to_cm(p):
    q=np.asarray(p,float)[...,[0,2,1]].copy();q[...,2]*=-1;return q*100

def run(exe,scalp,prior,out):
    exe=Path(exe).resolve();prior=Path(prior);out=Path(out).resolve();require(hi.digest(scalp)==SCALP_SHA and hi.digest(prior/'baseline-curves.npz')==CURVE_SHA and hi.digest(prior/'baseline-bindings.json')==BIND_SHA,'exact retained input required');out.mkdir(parents=True,exist_ok=False)
    mesh=hi.load(scalp);v=np.array(mesh['vertices_m']);f=np.array(mesh['triangles']);p=np.load(prior/'baseline-curves.npz',allow_pickle=False)['points_m'];meta=hi.load(prior/'baseline-bindings.json');indices=[0,192,384,576]
    require(all(np.linalg.norm(np.array(meta[i]['barycentric'])@v[f[meta[i]['triangle']]]-p[i,0])<1e-8 for i in indices),'prior roots invalid')
    q=to_cm(p[indices]);obj=out/'scalp.obj';obj.write_text(''.join('v %.12f %.12f %.12f\n'%tuple(x) for x in to_cm(v))+''.join('f %d %d %d\n'%tuple(x+1) for x in f));hi.dump(out/'guide-input.json',{'source_indices':indices,'points_cm_y_up':q.tolist(),'scalp_sha256':SCALP_SHA,'basis':'exact prior knots; x,z,-y times 100; no real reference'})
    transcript=[];seq=0
    with (out/'stderr.log').open('wb') as log:
        proc=subprocess.Popen([str(exe),'mcp','--root',str(out)],cwd=out,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True)
        def send(x):
            proc.stdin.write(json.dumps(x)+'\n');proc.stdin.flush()
        def req(method,params=None):
            nonlocal seq
            seq+=1;d={'jsonrpc':'2.0','id':seq,'method':method}
            if params is not None:d['params']=params
            send(d);r=json.loads(proc.stdout.readline());require(r.get('id')==seq and 'result' in r,'invalid MCP reply');return r['result']
        try:
            init=req('initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'codelv8-backlog-smoke','version':'1'}});send({'jsonrpc':'2.0','method':'notifications/initialized'});require(init['serverInfo']['name']=='groomlab','wrong server');tools=req('tools/list')['tools'];schema={t['name']:t['inputSchema'] for t in tools};hi.dump(out/'tool-inventory.json',tools)
            def call(name,args,expect_error=False):
                require(name in schema and set(args)<=set(schema[name].get('properties',{})) and set(schema[name].get('required',[]))<=set(args),'tool schema mismatch '+name);r=req('tools/call',{'name':name,'arguments':args});require(bool(r.get('isError'))==expect_error,'tool failed '+name+': '+str(r)[:600]);texts=[x['text'] for x in r['content'] if x['type']=='text'];data=json.loads(texts[-1]) if texts else {};transcript.append({'tool':name,'args':args,'result':data,'expected_error':expect_error});return data,r
            made,_=call('new_groom',{'name':'retained','mesh':'scalp.obj','scalp':'whole'});require(not made['summary']['errors'],'initial graph error')
            added,_=call('add_guides',{'groom':'retained','guides':[{'points':x.tolist()} for x in q],'snap':False});ids=added['ids'];require(len(ids)==4,'guide count')
            read,_=call('get_guides',{'groom':'retained','ids':ids,'with_points':True});got={x['id']:x['points'] for x in read['guides']};require(set(got)==set(ids),'guide IDs missing');a=np.asarray([got[i] for i in ids]);require(a.shape==q.shape,'guide point count changed');err=float(np.max(np.linalg.norm(a-q,axis=2))/100);require(err<.0005,'guide position drift >0.5mm')
            ev,_=call('evaluate',{'groom':'retained'});require(not ev['errors'] and 0<ev['strands']<=100000,'evaluation failed or budget exceeded')
            _,im=call('render_preview',{'groom':'retained','views':['front','back'],'size':512,'save_to':'preview.png'});png=next(x for x in im['content'] if x['type']=='image');require(png['mimeType']=='image/png' and base64.b64decode(png['data'])==(out/'preview.png').read_bytes(),'preview mismatch')
            with Image.open(out/'preview.png') as pic:require(len(pic.convert('RGB').getcolors(maxcolors=1000000))>50,'empty preview')
            call('save_groom',{'groom':'retained','path':'retained.groom'});opened,_=call('open_groom',{'path':'retained.groom','name':'reopened'});require(opened['summary']['strands']==ev['strands'],'roundtrip strand count')
            rr,_=call('get_guides',{'groom':'reopened','ids':ids,'with_points':True});again={x['id']:x['points'] for x in rr['guides']};require(again==got,'roundtrip guide positions changed')
            exp,_=call('export',{'groom':'reopened','path':'retained.usda','frames':'1'});require(exp['strandsPerFrame']==ev['strands'] and 'BasisCurves' in (out/'retained.usda').read_text(),'invalid USD export')
            call('save_groom',{'groom':'retained','path':'../outside.groom'},expect_error=True);require(not (out.parent/'outside.groom').exists(),'workspace escape')
            report={'scope':'hosted GroomLab core/MCP scripted fallback on same synthetic scalp, four prior guide curves; not independent AI Agent or physical/native tie parity','source_pin':PIN,'server':init['serverInfo'],'tool_count':len(tools),'guide_count':4,'points_per_guide':int(q.shape[1]),'max_import_error_m':err,'evaluated_strands':ev['strands'],'save_reopen_equal':True,'workspace_escape_refused':True,'usd_strands':exp['strandsPerFrame'],'sha256':{name:hi.digest(out/name) for name in ('scalp.obj','guide-input.json','retained.groom','retained.usda','preview.png')},'decision':'PASS_SCOPED_GROOMLAB_MCP','visual_gate':'REVIEW_REQUIRED'}
            hi.dump(out/'report.json',report)
        finally:
            hi.dump(out/'transcript.json',transcript);proc.stdin.close()
            try:proc.wait(timeout=20)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    require(proc.returncode==0,'server exit failure');return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('exe');p.add_argument('scalp');p.add_argument('prior');p.add_argument('out');a=p.parse_args();print(json.dumps(run(a.exe,a.scalp,a.prior,a.out),indent=2))
