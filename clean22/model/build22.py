"""Refresh the removable-buckle GLB with the matching corrected shell colors.

Standard library only. The new file keeps all 40 original hardware nodes,
their resources, and the print coordinate system. No mesh simplification.
"""
from pathlib import Path
import argparse,copy,hashlib,json,struct,collections
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
site=ROOT/'atlas/site/media'
REF22='53513b27beb805d2aecc67e507e67a9de4beef653da2b6627097266de72c3939'
REF23='161ebabee9b018beda8f53835c7d91472b870927051e554afc7b2ec0988287ad'
def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(raw):
    magic,version,total,n,kind=struct.unpack_from('<4sIII4s',raw)
    assert (magic,version,total,kind)==(b'glTF',2,len(raw),b'JSON') and n%4==0
    count,typ=struct.unpack_from('<I4s',raw,n+20)
    assert typ==b'BIN\0' and count%4==0 and count+n+28==len(raw)
    doc=json.loads(raw[20:20+n])
    body=raw[28+n:]
    assert doc['buffers']==[{'byteLength':len(body)}]
    last=0
    for item in doc['bufferViews']:
        assert item['buffer']==0 and 'byteStride' not in item
        start=item.get('byteOffset',0)
        assert start%4==0 and start>=last
        last=start+item['byteLength']
    assert last==len(body)
    for spec in doc['accessors']:
        assert not spec.get('byteOffset',0) and 'sparse' not in spec
        width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[spec['type']]
        size={5121:1,5123:2,5125:4,5126:4}[spec['componentType']]
        length=width*size*spec['count']
        assert length<=doc['bufferViews'][spec['bufferView']]['byteLength']<length+4
    return doc,body

def encode(doc,body):
    text=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8')
    text+=b' '*((-len(text))%4)
    head=struct.pack('<4sIII4s',b'glTF',2,28+len(text)+len(body),len(text),b'JSON')
    return head+text+struct.pack('<I4s',len(body),b'BIN\0')+body

def block(doc,body,k):
    item=doc['bufferViews'][doc['accessors'][k]['bufferView']]
    start=item.get('byteOffset',0)
    return body[start:start+item['byteLength']]

def inspect_shell(doc):
    assert doc['nodes'][0]=={'name':'Shell','mesh':0}
    a=doc['meshes'][0]['primitives']
    assert len(a)==1
    return a[0]

def save(name,data):
    dst=D/name
    if dst.exists() and dst.read_bytes()==data:return
    if dst.exists() and dst.suffix=='.glb':
        raise FileExistsError('Different GLB already exists: '+name)
    dst.write_bytes(data)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--assembly',type=Path,default=ROOT/'v3rev/views/studio.glb')
    parser.add_argument('--bare',type=Path,default=site/'hoyo-backshell-v23/main.glb')
    args=parser.parse_args()
    raw22=args.assembly.read_bytes()
    raw23=args.bare.read_bytes()
    assert sha(raw22)==REF22 and sha(raw23)==REF23, 'Unexpected source revision'
    original,a=load(raw22)
    corrected,b=load(raw23)
    shell=inspect_shell(original)
    bare=inspect_shell(corrected)
    assert len(original['nodes'])==41 and len(corrected['nodes'])==1
    assert original['materials'][shell['material']]==corrected['materials'][bare['material']]
    assert shell['attributes']==bare['attributes'] and shell['indices']==bare['indices']
    c=shell['attributes']['COLOR_0']
    index=shell['indices'];position=shell['attributes']['POSITION'];normal=shell['attributes']['NORMAL']
    for k in (index,position,normal):
        assert original['accessors'][k]==corrected['accessors'][k]
        assert block(original,a,k)==block(corrected,b,k)
    src,dst=original['accessors'][c],corrected['accessors'][c]
    assert src['componentType']==5121 and dst['componentType']==5123
    assert src['normalized'] and dst['normalized'] and src['type']==dst['type']=='VEC4'
    assert src['count']==dst['count']==original['accessors'][position]['count']
    channel=src['bufferView']
    assert sum(t['bufferView']==channel for t in original['accessors'])==1
    for mesh in original['meshes'][1:]:
        for prim in mesh['primitives']:
            assert c not in prim['attributes'].values() and c!=prim['indices']
    part=original['bufferViews'][channel]
    left=part['byteOffset'];right=left+part['byteLength']
    fresh=block(corrected,b,c)
    assert len(fresh)==8*dst['count'] and len(fresh)%4==0
    delta=len(fresh)-part['byteLength']
    body=a[:left]+fresh+a[right:]
    out=copy.deepcopy(original)
    out['accessors'][c]=dict(dst,bufferView=channel)
    out['bufferViews'][channel]['byteLength']=len(fresh)
    for item in out['bufferViews']:
        if item.get('byteOffset',0)>=right:item['byteOffset']+=delta
    out['buffers'][0]['byteLength']=len(body)
    result=encode(out,body)
    actual,new=load(result)
    assert actual==out and new==body
    assert new[:left]==a[:left] and new[left+len(fresh):]==a[right:]
    assert all(original[k]==actual[k] for k in original if k not in ('accessors','bufferViews','buffers'))
    for k,spec in enumerate(original['accessors']):
        if k==c:
            assert block(actual,new,k)==block(corrected,b,k)
        else:
            assert actual['accessors'][k]==spec and block(original,a,k)==block(actual,new,k)
    # Every indexed buffer in the corrected single-shell GLB is the prefix
    # of the new binary chunk. The remaining bytes are the unmodified fittings.
    assert new[:len(b)]==b
    assert all(block(actual,new,k)==block(corrected,b,k) for k in (position,normal,index,c))
    count=collections.Counter(n['name'].split('_')[0] for n in actual['nodes'][1:])
    assert count=={'A':20,'B':20}
    nfaces=sum(actual['accessors'][mesh['primitives'][0]['indices']]['count']//3 for mesh in actual['meshes'][1:])
    changed=sum(any(x[k]*257!=y[k] for k in range(3)) for x,y in zip(
        struct.iter_unpack('<4B',block(original,a,c)),struct.iter_unpack('<4H',fresh)))
    assert all(x[3]==65535 for x in struct.iter_unpack('<4H',fresh))
    info={'source_assembly_sha256':REF22,'source_shell_sha256':REF23,
          'studio.glb':{'sha256':sha(result),'bytes':len(result)},
          'back.glb':{'sha256':sha(raw23),'bytes':len(raw23)},
          'shell':{'vertices':src['count'],'triangles':actual['accessors'][index]['count']//3,
                   'identical_positions_normals_indices':True,'corrected_color_rgba16_unorm':True,
                   'all_corrected_shell_buffers_identical':True,'identical_resin_material':True,
                   'rgb_changed_vs_u8_expanded_to_u16':changed,
                   'sha256_per_attribute':{key:sha(block(actual,new,k)) for key,k in {
                    'POSITION':position,'NORMAL':normal,'COLOR_0':c,'indices':index}.items()}},
          'hardware':{'mesh_counts':dict(count),'triangles':nfaces,'all_original_nodes_and_materials_identical':True,
                      'all_hardware_bytes_identical':True,'hardware_sha256':sha(new[len(b):])},
          'unchanged_accessors':len(original['accessors'])-1}
    save('studio.glb',result)
    save('back.glb',raw23)
    save('audit.json',(json.dumps(info,indent=2)+'\n').encode('utf8'))
    print(json.dumps(info,indent=2))
if __name__=='__main__':main()
