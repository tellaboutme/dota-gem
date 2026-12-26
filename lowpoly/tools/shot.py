import sys; from look import *; from ground import *
x,y=map(float,sys.argv[1:3]); z=np.load(SHARE+"part.npz"); g=(z["L"]==0); a=[z[k][g] for k in ("T","kind","wet","path","shore","mean")]; ims=[]
for l in LOOKS: C=paint(*a,l); ims+=[view(a[0],C,(x,y),(960,560))[0]]
ims+=[view(a[0],paint(*a,"calm"),(x,y),(960,560),top=True)[0]]
kc=np.array([[.1,.4,.1],[.5,.3,.05],[.3,.3,.35]])[a[1]]; kc[a[2]]=[.05,.2,.5]; kc[a[3]]=[.5,.45,.2]; kc=kc*np.random.default_rng(1).uniform(.7,1.2,(len(kc),1)); ims+=[view(a[0],kc,(x,y),(960,560),top=True)[0]]
s=Image.new("RGB",(1920,1120)); [s.paste(im,(i%2*960,i//2*560)) for i,im in enumerate(ims)]; s.resize((1440,840)).save(sys.argv[3],quality=88)
