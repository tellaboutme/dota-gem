import json,struct,sys,numpy as np
def glb(f):
    b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); d=b[28+n:]
    out=[]
    for m in j['meshes']:
        for p in m['primitives']: a=j['accessors'][p['attributes']['POSITION']]; v=j['bufferViews'][a['bufferView']]; q=np.frombuffer(d,'<f4',a['count']*3,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3); out.append((list(p['attributes']),q.min(0).round(1).tolist(),q.max(0).round(1).tolist(),j['accessors'][p['indices']]['count']//3 if 'indices' in p else a['count']//3))
    print(f,j.get('nodes')[:2],out)
glb(sys.argv[1])
