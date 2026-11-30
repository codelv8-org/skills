"""Deterministic guide-to-ribbon utility; stdlib, no Blender required."""
import argparse, hashlib, json, math
from pathlib import Path

def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,s): return tuple(x*s for x in a)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):
    n=math.sqrt(dot(a,a))
    if n<1e-10: raise ValueError('zero vector or degenerate segment')
    return mul(a,1/n)
def project(a,t): return sub(a,mul(t,dot(a,t)))
def vec(a):
    if len(a)!=3 or not all(isinstance(x,(int,float)) and math.isfinite(x) for x in a): raise ValueError('invalid point')
    return tuple(float(x) for x in a)
def ribbon(g):
    p=[vec(x) for x in g['points']]; widths=g['widths_m']; r=g['uv_rect']; n=g.get('cross_segments',2); bow=g.get('bow',0.15)
    if len(p)<2 or len(widths)!=len(p) or not all(math.isfinite(w) and w>0 for w in widths): raise ValueError('invalid widths or points')
    if not isinstance(n,int) or not 1<=n<=8 or not math.isfinite(bow) or abs(bow)>1: raise ValueError('invalid cross segments or bow')
    if len(r)!=4 or not 0<=r[0]<r[2]<=1 or not 0<=r[1]<r[3]<=1: raise ValueError('invalid UV rectangle')
    seg=[unit(sub(b,a)) for a,b in zip(p,p[1:])]; arc=[0.0]
    for a,b in zip(p,p[1:]): arc.append(arc[-1]+math.sqrt(dot(sub(b,a),sub(b,a))))
    tang=[seg[0]]+[unit(add(a,b)) for a,b in zip(seg,seg[1:])]+[seg[-1]]
    w=unit(project(vec(g.get('width_axis',[1,0,0])),tang[0])); V=[]; UV=[]; F=[]
    for i,(a,t) in enumerate(zip(p,tang)):
        # Transport previous width via minimal rotation between tangent directions.
        if i:
            prev=tang[i-1]; axis=cross(prev,t); c=max(-1.,min(1.,dot(prev,t)))
            if c < -0.999999: raise ValueError('near-180 tangent reversal')
            w=add(add(w,cross(axis,w)),mul(cross(axis,cross(axis,w)),1/(1+c)))
            w=unit(project(w,t))
        b=unit(cross(t,w)); width=widths[i]; f=arc[i]/arc[-1]
        for j in range(n+1):
            q=2*j/n-1; V.append(add(add(a,mul(w,q*width/2)),mul(b,bow*width*(1-q*q))))
            UV.append((r[0]+(r[2]-r[0])*j/n,r[1]+(r[3]-r[1])*f))
        if i:
            for j in range(n):
                a0=(i-1)*(n+1)+j; a1=a0+1; b0=i*(n+1)+j; b1=b0+1
                F.extend([(a0,a1,b1),(a0,b1,b0)])
    return V,UV,F

def compile_mesh(data):
    if data.get('units')!='m' or not data.get('guides'): raise ValueError('meter units and nonempty guides required')
    out={'vertices':[],'uv':[],'triangles':[],'groups':[]}; ids=set()
    for g in data['guides']:
        if not isinstance(g['id'],str) or not g['id'] or g['id'] in ids: raise ValueError('duplicate or empty guide ID')
        ids.add(g['id']); v,u,f=ribbon(g); offset=len(out['vertices']); start=len(out['triangles'])
        out['vertices']+=v; out['uv']+=u; out['triangles'] += [tuple(i+offset for i in tri) for tri in f]
        out['groups'].append({'id':g['id'],'region':g['region'],'triangle_start':start,'triangle_count':len(f)})
    for a,b,c in out['triangles']:
        v=out['vertices']; n=cross(sub(v[b],v[a]),sub(v[c],v[a]))
        if dot(n,n)<1e-20: raise ValueError('degenerate triangle')
    return out

def write_outputs(data, folder):
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True); m=compile_mesh(data)
    p=folder/'card_mesh.json'; p.write_text(json.dumps(m,separators=(',',':')))
    with (folder/'cards.obj').open('w') as f:
        f.write('# Authored guide ribbons, meters, no material certification\n')
        for v in m['vertices']: f.write('v %.9g %.9g %.9g\n'%v)
        for uv in m['uv']: f.write('vt %.9g %.9g\n'%uv)
        for group in m['groups']:
            f.write('g '+''.join(c if c.isalnum() or c in '_-' else '_' for c in group['id'])+'\n')
            for tri in m['triangles'][group['triangle_start']:group['triangle_start']+group['triangle_count']]: f.write('f '+' '.join(f'{i+1}/{i+1}' for i in tri)+'\n')
    count=len(m['triangles']); limit=data.get('triangle_budget'); report={'status':'PASS' if limit is None or count<=limit else 'FAIL','scope':'ribbon geometry only','guide_count':len(data['guides']),'vertices':len(m['vertices']),'triangles':count,'triangle_budget':limit,'degenerate_triangles':0,'uv_in_unit_square':all(0<=u<=1 and 0<=v<=1 for u,v in m['uv']),'mesh_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'not_tested':['scalp attachment','likeness','texture bake','Blender','rig','engine performance']}
    (folder/'geometry_report.json').write_text(json.dumps(report,indent=2)); return report

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('guides'); a.add_argument('output'); x=a.parse_args(); print(json.dumps(write_outputs(json.loads(Path(x.guides).read_text()),x.output),indent=2))
