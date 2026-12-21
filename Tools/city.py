"""Triangulate LoD2 polygons, including holes, in the plane of each facade or roof."""
from circuit import *
from xml.etree import ElementTree as ET
from shapely.geometry import Polygon
from shapely import make_valid
import mapbox_earcut as ear
from ortho import colors

def houses(folder,zref,texture=True):
    footprints=[]
    count=0
    vertices=[]
    faces=[]
    flags=[]
    n=0
    for f in sorted(DATA.glob('*.gml')):
        for _,member in ET.iterparse(f,events=['end']):
            if not member.tag.endswith('}cityObjectMember'):continue
            added=False
            for kind in ('GroundSurface','WallSurface','RoofSurface'):
                for surface in member.findall('.//{*}'+kind):
                    for polygon in surface.findall('.//{*}Polygon'):
                        rings=[np.fromstring(item.text,sep=' ').reshape(-1,3)[:-1] for item in polygon.findall('.//{*}posList')]
                        if not rings or len(rings[0])<3:continue
                        v=rings[0]
                        if np.any(v[:,:2].min(0)<ORIGIN) or np.any(v[:,:2].max(0)>=END):continue
                        if kind=='GroundSurface':
                            footprints.append(make_valid(Polygon(v[:,:2])))
                            continue
                        normal=np.cross(v-v[0],np.roll(v,-1,0)-v[0]).sum(0)
                        if np.linalg.norm(normal)<1e-6:continue
                        dim=np.abs(normal).argmax()
                        v=np.concatenate(rings)
                        projected=np.ascontiguousarray(np.delete(v,dim,axis=1))
                        tri=ear.triangulate_float64(projected,np.cumsum(list(map(len,rings)),dtype='uint32')).reshape(-1,3)
                        if not len(tri):continue
                        # Swapping north and height to enter Unity reverses the winding.
                        if normal[dim]*(-1 if dim==1 else 1)>0:tri=tri[:,::-1]
                        faces.append(tri+n)
                        flags.append(np.full(len(v),kind=='RoofSurface'))
                        vertices.append(v)
                        n+=len(v)
                        added=True
            count+=added
            member.clear()
    print('Buildings',count,'footprints',len(footprints),n,'vertices',flush=True)
    v=np.concatenate(vertices)
    roof=np.concatenate(flags)
    rgb=np.full((len(v),3),[199,191,175],np.uint8)
    rgb[roof]=np.array([100,96,94])
    if texture:rgb[roof]=np.clip(colors(v[roof,:2]),48,177)
    with (folder/'LoD2.bin').open('wb') as f:
        np.array([len(v)],'<i4').tofile(f)
        (v-np.r_[ORIGIN,zref])[:,[0,2,1]].astype('<f4').tofile(f)
        np.c_[rgb,np.full(len(v),255,'u1')].tofile(f)
        np.concatenate(faces).astype('<i4').tofile(f)
    return footprints,count

if __name__=='__main__':houses(CACHE,296.93,False)
