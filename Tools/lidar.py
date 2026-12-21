"""Stream the combined LPG/LPO LAZ. Keep all road samples and density-reduced point layers."""
import os,time
os.environ.setdefault('RAYON_NUM_THREADS','8')
from circuit import *
import laspy
from ortho import colors
from scipy.ndimage import maximum_filter, gaussian_filter
def process(file,c):
    x,y=np.array(file.stem.split('_'),int)
    base=np.array([x,y])*1000
    target=CACHE/(file.stem+'.npz')
    if target.exists():return
    rng=np.random.default_rng(x*10000+y)
    with rasterio.open(file.with_suffix('.tif')) as dem:
        ground=dem.read(1)[::-1]
    mask=np.zeros((1000,1000),np.uint8)
    px,py=np.round(c['p']-base).astype(int).T
    good=(px>=-16)&(py>=-16)&(px<1016)&(py<1016)
    mask[py[good].clip(0,999),px[good].clip(0,999)]=1
    mask=maximum_filter(mask,25)
    classes=np.zeros(32,'i8')
    canopy=np.zeros((1000,1000),'f')
    samples=[[],[]]
    track=[[],[]]
    with laspy.open(file) as f:
        assert np.allclose(f.header.scales,.01)
        offset=np.round((f.header.offsets-np.r_[base,0])*100).astype(int)
        for pts in f.chunk_iterator(1500000):
            ax=pts.X+offset[0]
            ay=pts.Y+offset[1]
            cls=np.asarray(pts.classification)
            keep=(ax>=(ORIGIN[0]-base[0])*100)&(ay>=(ORIGIN[1]-base[1])*100)&(ax<(END[0]-base[0])*100)&(ay<(END[1]-base[1])*100)&(pts.withheld==0)
            if not keep.any(): continue
            cls=cls[keep]
            ax,ay,az=ax[keep],ay[keep],(pts.Z+offset[2])[keep]
            classes+=np.bincount(cls,minlength=32)
            ix,iy=(ax//100).clip(0,999),(ay//100).clip(0,999)
            dz=az*.01-ground[iy,ix]
            isground=cls==2
            valid=(cls!=7)&(cls!=18)&(dz>-2)&(dz<65)
            obj=valid&(~isground)&(dz>.15)
            np.maximum.at(canopy,(iy[obj],ix[obj]),dz[obj])
            near=mask[iy,ix]>0
            for idx,select in enumerate((isground,obj)):
                m=near&select
                if idx:m &= (dz<12)
                track[idx].append(np.stack([ax[m],ay[m],az[m]],1).astype('i4'))
                picks=rng.random(len(ax),dtype='f')<np.where(near,.055,.00075)
                m=select&picks
                samples[idx].append(np.stack([ax[m],ay[m],az[m]],1).astype('i4'))
    arrs=[np.concatenate(l) if l else np.empty((0,3),'i4') for l in track+samples]
    np.savez(target.with_suffix('.partial.npz'),ground=arrs[0],objects=arrs[1],g=arrs[2],o=arrs[3],canopy=canopy.astype('f2'),classes=classes)
    target.with_suffix('.partial.npz').replace(target)
    print('Classified',file.stem,dict(zip(np.flatnonzero(classes).tolist(),classes[classes!=0].tolist())),[len(a) for a in arrs],flush=True)

def pieces():
    for file in sorted(CACHE.glob('???_????.npz')):
        yield np.array(file.stem.split('_'),int)*1000,np.load(file)
def scatter(zref,folder,c,buildings):
    from shapely import contains_xy,prepare
    from shapely.ops import unary_union
    model=unary_union(buildings)
    prepare(model)
    at,*_=terrain()
    tree=cKDTree(c['p'])
    counts=np.zeros(32,'i8')
    n=[0,0,0]
    with (folder/'LPG.bin').open('wb') as fg,(folder/'LPO.bin').open('wb') as fo,(folder/'Forest.bin').open('wb') as ft:
        for base,data in pieces():
            counts+=data['classes']
            for i,(key,file) in enumerate([('g',fg),('o',fo)]):
                pts=data[key]*.01+np.r_[base,0]
                rgb=colors(pts[:,:2])
                pack=np.empty((len(pts),4),'<f4')
                pack[:,:3]=(pts-np.r_[ORIGIN,zref])[:,[0,2,1]]
                pack.view('u1')[:,12:15]=rgb
                pack.view('u1')[:,15]=255
                pack.tofile(file)
                n[i]+=len(pts)
            h=data['canopy'].astype('f')
            smooth_h=gaussian_filter(h,1.05)
            py,px=np.where((smooth_h==maximum_filter(smooth_h,7))&(smooth_h>3.8)&(h>4)&(h<49))
            pts=base+np.stack([px,py],axis=1)+.5
            dist,index=tree.query(pts)
            rgb=colors(pts).astype(float)
            keep=(dist>c['w'][index]*.5+4)&(~contains_xy(model,*pts.T))&(rgb[:,1]>rgb[:,0]*.86)&(rgb[:,0]<173)
            pos=pts[keep]
            trunk=at(pos)-zref-.25
            veg=h[py,px][keep]
            tone=np.clip(rgb[keep].mean(1)/110,.35,1)
            np.stack([pos[:,0]-ORIGIN[0],trunk,pos[:,1]-ORIGIN[1],veg,tone],1).astype('<f4').tofile(ft)
            n[2]+=len(pos)
    return dict(classes=counts.tolist(),groundSamples=n[0],objectSamples=n[1],trees=n[2])
if __name__=='__main__':
    c=circuit()
    while True:
        for p in sorted(DATA.glob('*.laz'),key=lambda p:p.stem!='356_5581'):
            process(p,c)
        if '--watch' not in sys.argv or len(list(pieces()))==56:break
        time.sleep(12)
