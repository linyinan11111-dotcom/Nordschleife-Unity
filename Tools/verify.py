"""Offline integrity checks. Compare coordinates among the glTF, Unity and tiled heightfields."""
from circuit import *
from road import clearance
import csv
def check():
    folder=Path('Bake')
    info=json.loads((folder/'World.json').read_text(encoding='utf8'))
    doc=json.loads((folder/'Road.gltf').read_text())
    assert doc['asset']['version']=='2.0'
    path=folder/'Road.bin'
    assert path.stat().st_size==doc['buffers'][0]['byteLength']
    coords,uv,indices=[np.fromfile(path,dtype=dt,count=a['count']*sz,offset=v['byteOffset']).reshape(-1,sz) for a,v,dt,sz in zip(doc['accessors'],doc['bufferViews'],['<f4','<f4','<u4'],[3,2,1])]
    assert np.isfinite(coords).all() and indices.max()<len(coords)
    assert (uv>=0).all() and (uv<=1).all()
    triangles=coords[indices.reshape(-1,3)].astype(float)
    normals=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
    assert np.all(normals[:,1]>0)
    xyz=coords.reshape(-1,17,3)
    assert np.array_equal(xyz[0],xyz[-1])
    xyz=xyz[np.where(np.any(xyz[1:]!=xyz[:-1],axis=(1,2)))[0]]
    samples=np.fromfile(folder/'Center.bin',dtype='<f4').reshape(-1,7)
    assert np.allclose(xyz[:,8,:]*[1,1,-1],samples[:,:3])
    length=np.linalg.norm(np.diff(np.vstack([samples[:,:3],samples[0,:3]]).astype(float),axis=0),axis=1).sum()
    assert abs(length-20832)<100 and 280<np.ptp(samples[:,1])<330
    grid=np.empty((RES*6+1,RES*7+1),'f')
    for i in range(7):
        for j in range(6):
            v=np.fromfile(folder/f'T{i}_{j}.raw','<u2').reshape(RES+1,RES+1)
            grid[RES*j:RES*(j+1)+1,RES*i:RES*(i+1)+1]=info['low']+v.astype(float)*(info['high']-info['low'])/65535
    gaps=clearance(grid,xyz[:,:,[0,2]]*[1,-1]+ORIGIN,xyz[:,:,1].astype(float)+info['low'],samples[:,6]>0,False)
    assert gaps['penetrations']==0 and gaps['maxEdgeGap']<.32
    at,*_=terrain()
    pts=np.array([[70,200],[380,5100],[6620,4775],[6930,115],[3360,2864]])
    heights=map_coordinates(grid,((pts*RES/TILE)[:,::-1]).T,order=1)
    error=abs(heights-at(pts+ORIGIN))
    assert error.max()<.18
    out=dict(closed=True,lengthMeters=float(length),triangles=len(normals),terrainSpotMaxError=float(error.max()),**gaps)
    print(out)
    Path('Checks/geometry.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':check()
