"""Second bounded studio repair, after first-batch rollback. Same guards, unused candidate audit views.
Lower IOR is deliberate artistic highlight suppression, not measured human hair physics.
"""
import argparse, json
import material_repair as mr

def candidates():
    out={}
    for name,ior,color in [('chiang-135',1.35,(.0003,.00015,.00008,1.)),('chiang-125',1.25,(.0003,.00015,.00008,1.)),('chiang-115',1.15,(.0003,.00015,.00008,1.)),('chiang-125-warm',1.25,(.003,.0015,.0008,1.))]:
        out[name]=('CHIANG','COLOR',{'Color':color,'IOR':ior,'Roughness':.42,'Radial Roughness':.40,'Coat':0.})
    return out

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('source');a.add_argument('out');q=a.parse_args();mr.TRIALS=candidates();print(json.dumps(mr.run(q.source,q.out),indent=2))
