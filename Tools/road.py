"""Fit local road surfaces, then constrain the shared terrain lattice to clear the ribbon."""
from circuit import *
from lidar import pieces
from scipy.ndimage import maximum_filter1d, median_filter, binary_closing, binary_opening
from scipy.stats import binned_statistic
from ortho import colors
from PIL import Image
import csv

COLS=17
frac=np.linspace(-.5,.5,COLS)
def surface(c,at):
    p,r,w=c['p'],c['r'],c['w']
    n=len(p)
    strip=p[:,None]+r[:,None]*w[:,None,None]*frac[None,:,None]
    dem=at(strip)
    # A bare-earth model drops through bridge decks. Interpolate from the approaches.
    bridge=maximum_filter1d(c['bridge'].astype('u1'),size=31,mode='wrap')>0
    for h in dem.T:
        h[bridge]=np.interp(np.flatnonzero(bridge),np.flatnonzero(~bridge),h[~bridge],period=n)
    tree=cKDTree(p)
    idxs=[];ds=[];zs=[];side=[]
    for base,file in pieces():
        for k in ('ground','objects'):
            xyz=file[k]*.01+np.r_[base,0]
            if not len(xyz):continue
            dist,i=tree.query(xyz[:,:2],workers=6)
            u=np.sum((xyz[:,:2]-p[i])*r[i],axis=1)/w[i]
            # Remove outliers against the expected deck. Use elevated returns on bridges.
            h=map_coordinates(dem,[i,np.clip((u+.5)*(COLS-1),0,COLS-1)],order=1)
            if k=='objects':
                ok=(np.abs(u)<.51)&bridge[i]&(np.abs(xyz[:,2]-h)<1.65)
                lateral=u*w[i]
                dz=xyz[:,2]-at(xyz[:,:2])
                rail=(np.abs(lateral)>w[i]*.5+.3)&(np.abs(lateral)<w[i]*.5+6)&(dz>.34)&(dz<1.05)
                side.append(np.stack([i[rail],lateral[rail]],1))
            else:
                ok=(np.abs(u)<.51)&(np.abs(xyz[:,2]-h)<np.where(bridge[i],1.65,.42))
            idxs.append(i[ok]);ds.append(u[ok]);zs.append(xyz[ok,2])
    prof=dem.astype(float)
    cnt=np.zeros(n,int)
    if idxs:
        i,u,z=map(np.concatenate,(idxs,ds,zs))
        j=np.clip(np.rint((u+.5)*(COLS-1)).astype(int),0,COLS-1)
        cnt=np.bincount(i,minlength=n)
        # Median in 1 m longitudinal by ~0.5 m lateral bins. Preserve the Karussell break in slope.
        bins=i*COLS+j
        values=binned_statistic(bins,z,'median',bins=n*COLS,range=(-.5,n*COLS-.5)).statistic.reshape(n,COLS)
        mass=np.isfinite(values).astype(float)
        estimate=smooth(np.nan_to_num(values),1.25)/np.maximum(smooth(mass,1.25),.00001)
        valid=smooth(mass,1.25)>.21
        prof[valid]=estimate[valid]
        # For decks, estimate a robust slope through the inner lanes. Rail returns can be taller than the surface.

        for a in np.flatnonzero(bridge):
            ok=valid[a] & (np.abs(frac)<.42)
            if ok.sum()<6: continue
            coef=np.polyfit(frac[ok],estimate[a,ok],1)
            for _ in range(3):
                resid=estimate[a]-np.polyval(coef,frac)
                coef=np.polyfit(frac[ok],estimate[a,ok],1,w=np.minimum(1,.045/(abs(resid[ok])+.001)))
            deck=np.polyval(coef,frac)
            prof[a]=np.where(valid[a],np.clip(estimate[a],deck-.055,deck+.055),deck)
        # Blend abrupt one-sided data loss along the run, preserving curvature on both sides.
        prof[bridge]=smooth(prof,2.4)[bridge]
    prof=smooth(prof,1.05)
    prof[:,1:-1]=.14*prof[:,:-2]+.72*prof[:,1:-1]+.14*prof[:,2:]
    # Accumulate linear elevated roadside features. Require a run of consistent observations.
    rails=[]
    if side:
        i,d=np.concatenate(side).T
        i=i.astype(int)
        for sign in [-1,1]:
            b=(d*sign/.25).round().astype(int).clip(0,51)
            accum=np.zeros((n,52))
            np.add.at(accum,(i,b),1)
            accum[:,:12]=0
            density=gaussian_filter1d(smooth(accum,3),1,axis=1)
            offsets=np.argmax(density,1)*.25
            valid=(density.max(1)>.34)&(offsets>w/2+.25)
            valid=binary_opening(binary_closing(valid,structure=np.ones(9)),structure=np.ones(13))
            offsets=np.maximum(w/2+.45,smooth(median_filter(offsets,9,mode='wrap'),3))
            xy=p+sign*offsets[:,None]*r
            h=smooth(at(xy).astype(float),2)
            h[bridge]=np.maximum(h[bridge],prof[bridge,COLS//2])
            for a,b in zip(*[np.flatnonzero(np.diff(np.r_[False,valid,False].astype(int))==k) for k in (1,-1)]):
                if b-a>10:rails.append(np.c_[xy[a:b],h[a:b]])
    return strip,prof,cnt,bridge,rails

def base_grid(at):
    grid=np.empty((RES*6+1,RES*7+1),'f')
    for y in range(0,len(grid),120):
        j,i=np.mgrid[y:min(y+120,len(grid)),:grid.shape[1]]
        grid[y:y+120]=at(ORIGIN+np.stack([i,j],-1)*(TILE/RES))
    return grid

def carve(c,grid,prof,bridge):
    p,r,t,w=c['p'],c['r'],c['t'],c['w']
    tree=cKDTree(p)
    step=TILE/RES
    # Unique nearby lattice nodes. All tiles share the exact same border samples.
    offsets=np.mgrid[-11:12,-11:12].reshape(2,-1).T
    flat=np.unique((np.round((p-ORIGIN)/step).astype('i4')@[1,grid.shape[1]])[:,None]+offsets@[1,grid.shape[1]])
    iy,ix=np.divmod(flat,grid.shape[1])
    q=ORIGIN+np.stack([ix,iy],1)*step
    dist,i=tree.query(q,workers=8)
    u=((q-p[i])*r[i]).sum(1)
    v=((q-p[i])*t[i]).sum(1)
    col=(u/w[i]+.5)*(COLS-1)
    h=map_coordinates(prof,[i+v,col.clip(0,COLS-1)],order=1,mode='grid-wrap')
    shoulder=np.maximum(0,np.abs(u)-w[i]*.5)
    old=grid[iy,ix]
    alpha=np.clip((shoulder-1.2)/3.4,0,1)
    blend=alpha*alpha*(3-2*alpha)
    delta=np.where(bridge[i],np.minimum(0,h-old),h-old)
    grid[iy,ix]=old+(1-blend)*(delta-.048)

def clearance(grid,strip,prof,bridge,fix=True):
    # Test all vertices and edge/diagonal midpoints against both possible terrain triangulations.
    q=(strip-ORIGIN)*RES/TILE
    xy=np.concatenate([q,(q+np.roll(q,-1,0))/2,(q+np.roll(q,-1,1))[:,:-1]/2,(np.roll(q,-1,0)+np.roll(q,-1,1))[:,:-1]/2],1)
    z=np.concatenate([prof,(prof+np.roll(prof,-1,0))/2,(prof+np.roll(prof,-1,1))[:,:-1]/2,(np.roll(prof,-1,0)+np.roll(prof,-1,1))[:,:-1]/2],1)
    x,y=xy.astype(int).transpose(2,0,1)
    dx,dy=xy.transpose(2,0,1)-[x,y]
    a,b,d,e=grid[y,x],grid[y,x+1],grid[y+1,x],grid[y+1,x+1]
    h0=a+(b-a)*dx+(d-a)*dy
    twist=e+a-b-d
    top=h0+np.maximum(twist*np.minimum(dx,dy),twist*np.maximum(dx+dy-1,0))
    gap=z-top
    if fix:
        cut=.027-gap
        bad=cut>0
        for xx in (0,1):
            for yy in (0,1):
                np.minimum.at(grid,(y[bad]+yy,x[bad]+xx),grid[y[bad]+yy,x[bad]+xx]-cut[bad])
    edge=gap[~bridge][:,[0,COLS-1]]
    return dict(samples=gap.size,minimumGap=float(gap.min()),maxEdgeGap=float(edge.max()),p99EdgeGap=float(np.percentile(edge,99)),penetrations=int((gap<=0).sum()))
def road_stats(c,prof,cnt,bridge):
    center=prof[:,COLS//2]
    xyz=np.c_[c['p'],center]
    lengths=np.linalg.norm(np.roll(xyz,-1,axis=0)-xyz,axis=1)
    bank=np.degrees(np.arctan((prof[:,-1]-prof[:,0])/c['w']))
    k=next(a['index'] for a in c['labels'] if a['name']=='Karussell')
    section=prof[k:k+140]
    local=np.degrees(np.arctan(np.diff(section,axis=1)*(COLS-1)/c['w'][k:k+140,None]))
    return dict(length3d=float(lengths.sum()),minCenter=float(center.min()),maxCenter=float(center.max()),relief=float(np.ptp(center)),maxGrade=float(abs(np.diff(center)).max()),lidarStations=int(np.sum(cnt>0)),lidarReturns=int(cnt.sum()),karussellBank=float(bank[k:k+140].max()),karussellLocalBank=float(local.max()),karussellReturns=int(cnt[k:k+140].sum()),bridgeStations=int(bridge.sum())),bank,np.r_[0.,np.cumsum(lengths[:-1])]
if __name__=='__main__':
    c=circuit()
    at,lo,hi=terrain()
    q,h,cnt,bridge,rails=surface(c,at)
    print(road_stats(c,h,cnt,bridge)[0])
    print('Rails',len(rails))
    grid=base_grid(at)
    carve(c,grid,h,bridge)
    print('Before',clearance(grid,q,h,bridge))
    print('After',clearance(grid,q,h,bridge,False))


