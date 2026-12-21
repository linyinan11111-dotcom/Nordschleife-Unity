"""Cache JP2 at original scale. Source and exported JPG are north-up, no vertical resampling offsets."""
from circuit import *
from PIL import Image, ImageDraw
import time
Image.MAX_IMAGE_PIXELS=150000000

def convert(path):
    target=CACHE/(path.stem+'.rgb')
    if target.exists():return
    x,y=np.array(path.stem.split('_'),int)*1000
    a,b,d,e,c,f=np.loadtxt(path.with_suffix('.j2w'))
    assert np.allclose([a,b,d,e,c,f],[.2,0,0,-.2,x+.1,y+1999.9],rtol=0,atol=.001)
    with rasterio.Env(GDAL_NUM_THREADS='6',OPJ_NUM_THREADS='4'),rasterio.open(path) as img:
        assert img.shape==(10000,10000)
        rgb=img.read((1,2,3)).transpose(1,2,0)
        np.ascontiguousarray(rgb).tofile(target.with_suffix('.tmp'))
    target.with_suffix('.tmp').replace(target)
    print('Decoded',path,flush=True)
def pixels(x,y):
    return np.memmap(CACHE/f'{x}_{y}.rgb',mode='r',dtype='u1',shape=(10000,10000,3))
def colors(p):
    n=p.shape
    p=p.reshape(-1,2)
    out=np.zeros((len(p),3),'u1')
    tiles=(p//2000).astype('i4')*2
    for x in np.unique(tiles[:,0]):
        for y in np.unique(tiles[tiles[:,0]==x,1]):
            sel=(tiles[:,0]==x)&(tiles[:,1]==y)
            ix,iy=np.floor((p[sel]-[1000*x,1000*y])*5).astype(int).clip(0,9999).T
            out[sel]=pixels(x,y)[9999-iy,ix]
    return out.reshape(n[:-1]+(3,))
def rect(x,y,w,h):
    x,y,w,h=map(int,(x,y,w,h))
    patch=np.empty((5*h,5*w,3),'u1')
    for xx in range(x//2000*2000,x+w,2000):
        for yy in range(y//2000*2000,y+h,2000):
            x0,x1=max(x,xx),min(x+w,xx+2000)
            y0,y1=max(y,yy),min(y+h,yy+2000)
            source=pixels(xx//1000,yy//1000)
            patch[(y+h-y1)*5:(y+h-y0)*5,(x0-x)*5:(x1-x)*5]=source[(yy+2000-y1)*5:(yy+2000-y0)*5,(x0-xx)*5:(x1-xx)*5]
    return Image.fromarray(patch)
def pilot():
    c=circuit()
    x,y=356685,5581840
    crop=rect(x,y,215,160)
    crop.save('Checks/Karussell-ortho.png')
    d=ImageDraw.Draw(crop)
    for side,col in [(0,'#ffb631'),(-1,'#50fbfb'),(1,'#50fbfb')]:
        p=c['p']+side*c['w'][:,None]*.5*c['r']
        q=(p-[x,y+160])*[5,-5]
        d.line(list(map(tuple,q)),fill=col,width=2)
    crop.save('Checks/Karussell-alignment.png')
if __name__=='__main__':
    done=False
    while not done:
        files=sorted(DATA.glob('*.jp2'),key=lambda p:p.stem!='356_5580')
        for path in files:
            if not path.with_suffix('.j2w').exists():continue
            convert(path)
            if path.stem=='356_5580' and not Path('Checks/Karussell-alignment.png').exists():pilot()
        done=len(list(CACHE.glob('*.rgb')))==20 or '--watch' not in sys.argv
        if not done:time.sleep(10)
