"""Inspect a user-provided extension archive without extracting or executing it."""
import argparse, hashlib, json, stat, zipfile, pathlib, re, tomllib

def inspect(path,expected=None,blender=None):
    p=pathlib.Path(path)
    with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if expected and digest.lower()!=expected.lower(): raise ValueError('SHA256 mismatch')
    with zipfile.ZipFile(p) as z:
        entries=z.infolist(); names=set(); manifests=[]
        for e in entries:
            n=e.filename.replace('\\','/'); q=pathlib.PurePosixPath(n)
            if q.is_absolute() or '..' in q.parts or re.match(r'^[A-Za-z]:',n) or stat.S_ISLNK(e.external_attr>>16) or n in names: raise ValueError('unsafe or duplicate archive member')
            names.add(n)
            if q.name=='blender_manifest.toml': manifests.append(e)
        if len(manifests)>1: raise ValueError('ambiguous manifests')
        manifest=None
        if manifests:
            if manifests[0].file_size>262144: raise ValueError('manifest too large')
            manifest=tomllib.loads(z.read(manifests[0]).decode())
        version_ok=None
        if blender and manifest:
            def ver(v): return tuple(int(s) for s in v.split('.'))
            v=ver(blender); lo=manifest.get('blender_version_min'); hi=manifest.get('blender_version_max'); version_ok=(not lo or v>=ver(lo)) and (not hi or v<ver(hi))
        return {'sha256':digest,'pinned':expected is not None,'files':len(entries),'uncompressed_bytes':sum(e.file_size for e in entries),'manifest':manifest,'version_range_match':version_ok,'native_binaries':[n for n in sorted(names) if n.lower().endswith(('.dll','.so','.dylib','.exe','.pyd'))],'status':'STATIC_INSPECTION_ONLY','limitations':['No code executed','Not a security or license certification','Missing manifest may be legacy add-on; review vendor docs']}
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('archive'); a.add_argument('--sha256'); a.add_argument('--blender'); x=a.parse_args(); print(json.dumps(inspect(x.archive,x.sha256,x.blender),indent=2,default=str))
