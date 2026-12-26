import sys; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dota_mesh import *
b,w=paks()
def obj(P,f):
    v,i=np.unique(np.round(P.reshape(-1,3),3),axis=0,return_inverse=True); i=i.reshape(-1,3); i=i[(i[:,0]!=i[:,1])&(i[:,1]!=i[:,2])&(i[:,0]!=i[:,2])]
    open(f,'w').write(''.join('v %g %g %g\n'%tuple(x) for x in v)+''.join('f %d %d %d\n'%tuple(x+1) for x in i))
for n in ('river_rocks001_0','cliff_wall003_0','statue001_0'):
    p=Model(b.read(next(x for x in b.index if 'agg_prop_'+n in x))).parts[0]; obj(places(p),n+'.obj'); print(n,len(p['tri']))
p=Model(w.read('models/props_structures/ramp_ext_rt_001a.vmdl_c')); obj(np.concatenate([places(q) for q in p.parts]),'ramp.obj')
