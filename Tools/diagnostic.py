from road import *
c=circuit()
at,lo,hi=terrain()
p,h,counts,bridge,rails=surface(c,at)
z=h[:,8]
grade=np.diff(z)
for i in np.argsort(abs(grade))[-10:]:
    print(i,round(float(grade[i]),4),bridge[i],np.round(z[i-5:i+6],2),counts[i-5:i+6])
print('No point stations',np.flatnonzero(counts==0))
for i in np.flatnonzero(np.diff(bridge.astype(int))==1):
    ix=np.arange(i-5,i+81,5)%len(bridge)
    print(i,'approach',np.round(z[ix],2),counts[ix])
cross=np.max(abs(np.diff(h,axis=1)/(c['w']/16)[:,None]),1)
print('steepest',[(int(i),round(cross[i],3)) for i in np.argsort(cross)[-12:]])
print('rail total',sum(len(r) for r in rails))
for i,r in enumerate(rails):
    if abs(np.diff(r[:,-1])).max()>.5:print('rail jump',i,len(r),round(float(abs(np.diff(r[:,-1])).max()),2))
np.savez(CACHE/'profile.npz',h=h,counts=counts,bridge=bridge)
