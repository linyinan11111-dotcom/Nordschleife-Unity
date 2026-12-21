"""Save the exact, coloured, decimated point subsets used by Unity in projected LAZ."""
from circuit import *
from pyproj import CRS
import laspy
def layers():
    folder=Path('Bake')
    info=json.loads((folder/'World.json').read_text(encoding='utf8'))
    for k,code in [('LPG',2),('LPO',20)]:
        dat=np.fromfile(folder/(k+'.bin'),'<f4').reshape(-1,4)
        xyz=dat[:,[0,2,1]].astype(float)+np.r_[ORIGIN,info['low']]
        rgb=dat.view('u1')[:,12:15].astype('u2')*257
        header=laspy.LasHeader(point_format=7,version='1.4')
        header.add_crs(CRS.from_epsg(25832))
        header.offsets=np.r_[ORIGIN,0.]
        header.scales=np.full(3,.01)
        dst=laspy.LasData(header)
        dst.x,dst.y,dst.z=xyz.T
        dst.classification=np.full(len(dat),code,'u1')
        dst.red,dst.green,dst.blue=rgb.T
        path=folder/(k+'-RGB.laz')
        dst.write(path)
        with laspy.open(path) as f:
            assert f.header.point_count==len(dat)
            assert f.header.parse_crs().to_epsg()==25832
            assert np.all(f.header.mins[:2]>=ORIGIN) and np.all(f.header.maxs[:2]<=END)
            print(path,f.header.point_count,f.header.mins,f.header.maxs)
if __name__=='__main__':layers()
