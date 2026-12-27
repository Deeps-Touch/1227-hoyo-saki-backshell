"""Read-only comparison of v2.0 geometry against the released reference build."""
import argparse,hashlib,json,math
from project20 import BODY

# SHA-256 applies to the binary STL. Archive timestamps in a 3MF may differ.
REFERENCE={
 'back':(584348,73,574.294129373449,[231.7978515625,292.7664031982422,225.10857391357422],
         '2c98032c33e988d8c284cf343be41284e10c20a55fd4efc4b05c19654b90e10c'),
 'badge':(36794,0,23.86590278573519,[91.49000549316406,23.537124633789062,47.18780297040939],
          '59c70746ad3aa6f71ab50f78d00362c6036a88cc457a2cdcee9200b26f162902'),
}
STUDIO_HASH='b4180b9fc310f824eeb8747dcd58b200a09f847fe08c49500994f3ebf9092825'
def sha(p):
 return hashlib.sha256(p.read_bytes()).hexdigest()
def check(name):
 faces,holes,volume,box,reference=REFERENCE[name]
 info=json.loads((BODY/(name+'_audit.json')).read_text(encoding='utf8'))
 report=info['check']
 h=sha(BODY/(name+'.stl'))
 if h!=info['stl_sha256'] or h!=report['sha256'] or sha(BODY/(name+'.3mf'))!=info['mf3_sha256']:
  raise ValueError('The part and its build audit do not match: '+name)
 if not (report['single_closed_oriented_shell_check'] and report['edge_connected_components']==1
         and report['cgal_pairs']==0 and report['euler_characteristic']==2-2*holes
         and info['exact']['handles']==holes and info['mf3_loaded_unit']=='millimeter'):
  raise ValueError('Unexpected topology or 3MF unit: '+name)
 print(name,report['faces'],'faces,',info['volume_cm3'],'cm3,',h)
 if not (h==reference and faces==report['faces'] and math.isclose(info['volume_cm3'],volume,abs_tol=1e-6)
         and max(abs(a-b) for a,b in zip(info['extents'],box,strict=True))<1e-5):
  raise ValueError('This is not the exact reference STL. Review your parameters, dependencies and geometry.')
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('--coupon',action='store_true',help='Also require the badge coupon')
 args=parser.parse_args()
 check('back')
 if args.coupon:check('badge')
 if sha(BODY/'photo_frame/back.stl')!=STUDIO_HASH:
  raise ValueError('The mesh for studio rendering differs from the reference STL.')
 print('Reference STLs matched, including the studio coordinate copy.')
