"""Shared metric grid. Horizontal arrays are east,north. All height grids here start in the SW."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter1d
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from pyproj import Transformer
import rasterio
sys.path.insert(0,str(Path(__file__).parent/'libs'))
DATA=Path('Data')
CACHE=Path('Cache')
CACHE.mkdir(exist_ok=True)
ORIGIN=np.array([351600.,5577700.])
SIZE=np.array([7000,5700])
END=ORIGIN+SIZE
TILE=np.array([1000,950])
RES=1024
KAR=np.array([356780.,5581900.])
def smooth(v,s=2):
    return gaussian_filter1d(v,s,axis=0,mode='wrap')
def circuit():
    elements=json.loads((DATA/'route.json').read_text(encoding='utf8'))['elements']
    by_id={o['id']:o for o in elements if o['type']=='node'}
    ways={o['id']:o for o in elements if o['type']=='way'}
    r=next(x for x in elements if x['type']=='relation' and x['id']==38566)
    seq=[ways[m['ref']] for m in r['members'] if m['type']=='way']
    start=next(x for x in seq if x['tags'].get('name')=='T13')
    order=[]
    head=start['nodes'][0]
    while seq:
        nxt=[x for x in seq if x['nodes'][0]==head]
        assert len(nxt)==1,'OSM topology or driving direction changed'
        x=nxt[0]
        assert x['tags'].get('oneway')=='yes'
        seq.remove(x)
        order.append(x)
        head=x['nodes'][-1]
    assert head==start['nodes'][0]
    ids=sum([x['nodes'][:-1] for x in order],[])+[head]
    ll=[(by_id[i]['lon'],by_id[i]['lat']) for i in ids]
    nodes=np.array(Transformer.from_crs(4326,25832,always_xy=True).transform(*zip(*ll))).T
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(nodes,axis=0),axis=1))]
    assert np.all(np.diff(s)>0) and abs(s[-1]-20832)<250
    sp=CubicSpline(s,nodes,bc_type='periodic')
    dense=sp(np.linspace(0,s[-1],int(s[-1]*10)))
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(dense,axis=0),axis=1))]
    length=arc[-1]
    station=np.linspace(0,length,round(length),endpoint=False)
    center=smooth(np.array([np.interp(station,arc,q) for q in dense.T]).T,1.35)
    tangent=np.roll(center,-1,axis=0)-np.roll(center,1,axis=0)
    tangent/=np.linalg.norm(tangent,axis=1)[:,None]
    right=tangent[:,[1,0]]*[1,-1]
    cuts=np.cumsum([0]+[len(x['nodes'])-1 for x in order])
    bounds=np.interp(s[cuts],np.linspace(0,s[-1],len(arc)),arc)
    sections=np.searchsorted(bounds,station,side='right')-1
    widths=np.array([float(x['tags']['width']) for x in order])
    bridge=np.array([x['tags'].get('bridge')=='yes' for x in order])[sections]
    labels=[]
    for i,x in enumerate(order):
        name=x['tags'].get('name','')
        if name and name!='Nürburgring Nordschleife' and (not labels or labels[-1]['name']!=name):
            labels.append(dict(name=name,index=int(np.searchsorted(station,bounds[i])),way=x['id']))
    return dict(p=center,t=tangent,r=right,w=smooth(widths[sections],4),bridge=bridge,labels=labels,
                way=np.array([x['id'] for x in order])[sections],s=station,length=length,osmLength=s[-1],
                memberCount=len(order),version=r['version'])
def terrain(pilot=False):
    base=np.array([356000,5581000]) if pilot else np.array([351000,5577000])
    dims=[1000,2000] if pilot else [8000,7000]
    dem=np.full(dims[::-1],np.nan,np.float32)
    for x in range(0,dims[0],1000):
        for y in range(0,dims[1],1000):
            ix,iy=base+[x,y]
            with rasterio.open(DATA/f'{ix//1000}_{iy//1000}.tif') as src:
                assert tuple(src.transform)[:6]==(1,0,ix,0,-1,iy+1000)
                dem[y:y+1000,x:x+1000]=src.read(1)[::-1]
    assert 100<dem.min()<dem.max()<900
    if pilot:roi=dem
    else:
        x,y=(ORIGIN-base).astype(int)
        roi=dem[y:y+SIZE[1],x:x+SIZE[0]]
    def at(points):
        coords=np.moveaxis((points-base-.5)[...,::-1],-1,0)
        return map_coordinates(dem,coords,order=1,mode='nearest')
    return at,float(roi.min()),float(roi.max())

if __name__=='__main__':
    c=circuit()
    print(c['memberCount'],c['osmLength'],c['length'],c['p'].min(0),c['p'].max(0))
    k=next(i['index'] for i in c['labels'] if i['name']=='Karussell')
    print(k,c['p'][k:k+180:20])
    print('LAZ corridor',sorted(set(map(tuple,(c['p']//1000).astype(int)))))
    at,*_=terrain(True)
    strip=c['p'][:,None,:]+np.linspace(-.5,.5,11)[None,:,None]*c['r'][:,None,:]*c['w'][:,None,None]
    for i in range(k-20,k+140,10):
        h=at(strip[i]);print(i,np.round(h,2),'slope deg',round(np.degrees(np.arctan((h[-1]-h[0])/c['w'][i])),1))

