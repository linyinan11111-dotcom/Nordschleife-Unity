"""Write terrain, an interoperable glTF, and compact Unity scene inputs."""
from road import *
from ortho import rect
from city import houses
from lidar import scatter
import struct
OUT=Path('Bake')
OUT.mkdir(exist_ok=True)
credits='©GeoBasis-DE / LVermGeoRP · © OpenStreetMap contributors'

def tiles(grid,lo,hi,images):
    heights=np.rint(np.clip((grid.astype(float)-lo)/(hi-lo),0,1)*65535).astype('<u2')
    overview=Image.new('RGB',(1750,1425))
    for y in range(6):
        for x in range(7):
            path=OUT/f'T{x}_{y}'
            block=heights[y*RES:y*RES+RES+1,x*RES:x*RES+RES+1]
            block.tofile(path.with_suffix('.raw'))
            if images:
                jpg=path.with_suffix('.jpg')
                if not jpg.exists():
                    patch=rect(*(ORIGIN+TILE*[x,y]),*TILE)
                    patch.save(jpg,quality=94,subsampling=0)
                with Image.open(jpg) as full:
                    full.draft('RGB',(250,238))
                    overview.paste(full.resize((250,238)),(250*x,round((5-y)*237.5)))
    if images:overview.save('Checks/Overview.jpg',quality=94)
    seams=0
    for x in range(7):
        for y in range(6):
            def read(a,b):return np.fromfile(OUT/f'T{a}_{b}.raw','<u2').reshape(RES+1,RES+1)
            v=read(x,y)
            if x:assert np.array_equal(read(x-1,y)[:,-1],v[:,0]);seams+=1
            if y:assert np.array_equal(read(x,y-1)[-1],v[0]);seams+=1
    print(seams,'identical terrain boundaries')
    return heights.astype(float)*(hi-lo)/65535+lo,seams

def gltf(folder,c,strip,prof,lo,begin,end,parts=16):
    # glTF +Z south. UV starts at the top of each image in glTF.
    n=len(prof)
    size=128*parts
    stride=8192 if parts>1 else 2048
    atlas=np.empty((stride,size,3),np.uint8)
    xyz=[];uv=[];tri=[];off=0
    bounds=np.linspace(begin,end,parts+1,dtype=int)
    for part,(a,b) in enumerate(zip(bounds,bounds[1:])):
        rows=np.arange(a,b+1)%n
        loc=strip[rows]-ORIGIN
        xyz.append(np.stack([loc[:,:,0],prof[rows]-lo,-loc[:,:,1]],2).reshape(-1,3))
        jj,ii=np.mgrid[:len(rows),:COLS]
        uv.append(np.stack([(part*128+16+ii*96/(COLS-1))/size,(jj*5+16)/stride],2).reshape(-1,2))
        i=(jj*COLS+ii)[:-1,:-1].ravel()+off
        tri.append(np.stack([i,i+1,i+COLS,i+1,i+COLS+1,i+COLS],1).reshape(-1))
        off+=len(rows)*COLS
        row=np.minimum(np.arange(stride),5*(b-a)+32)
        s=(row+.5-16)/5+a
        t=s-np.floor(s)
        k=np.floor(s).astype(int)%n
        v=((np.arange(128)+.5-16)/96).clip(0,1)
        ends=strip[k][:,[0,-1]]*(1-t[:,None,None])+strip[(k+1)%n][:,[0,-1]]*t[:,None,None]
        xy=ends[:,0:1]+(ends[:,1:2]-ends[:,0:1])*v[None,:,None]
        atlas[:,part*128:part*128+128]=colors(xy)
    Image.fromarray(atlas).save(folder/'Road.jpg',quality=96,subsampling=0)
    pos=np.concatenate(xyz).astype('<f4')
    tex=np.concatenate(uv).astype('<f4')
    indices=np.concatenate(tri).astype('<u4')
    views=[];access=[]
    with (folder/'Road.bin').open('wb') as file:
        for i,(arr,kind) in enumerate(zip((pos,tex,indices),('VEC3','VEC2','SCALAR'))):
            views.append(dict(buffer=0,byteOffset=file.tell(),byteLength=arr.nbytes,target=34963 if i==2 else 34962))
            access.append(dict(bufferView=i,componentType=5125 if i==2 else 5126,count=len(arr),type=kind))
            if not i:access[-1].update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
            arr.tofile(file)
        byteCount=file.tell()
    doc=dict(asset=dict(version='2.0',copyright=credits),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name='Nordschleife')],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=0,TEXCOORD_0=1),indices=2,material=0)])],
        materials=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),roughnessFactor=.92,metallicFactor=0))],
        images=[dict(uri='Road.jpg')],textures=[dict(source=0)],buffers=[dict(byteLength=byteCount,uri='Road.bin')],bufferViews=views,accessors=access)
    (folder/'Road.gltf').write_text(json.dumps(doc,indent=2))
    return len(pos),len(indices)

def export(pilot=False,preview=False):
    c=circuit()
    at,lo,hi=terrain()
    strip,h,cnt,bridge,rails=surface(c,at)
    stats,bank,s=road_stats(c,h,cnt,bridge)
    print(stats,flush=True)
    k=next(a['index'] for a in c['labels'] if a['name']=='Karussell')
    pilot_path=Path('Checks/Pilot')
    pilot_path.mkdir(exist_ok=True)
    gltf(pilot_path,c,strip,h,lo,k-55,k+230,1)
    np.savetxt(pilot_path/'Karussell.csv',np.c_[s[k:k+150],cnt[k:k+150],bank[k:k+150],h[k:k+150]],delimiter=',',fmt='%.4f',header='metres,points,bank_degrees,'+','.join(f'height_{j}' for j in range(COLS)))
    if pilot:return
    num=len(list(pieces()))
    if not preview:assert num==56,'Use --preview only for an intermediate build'
    assert len(list(CACHE.glob('*.rgb')))==20
    grid=base_grid(at)
    carve(c,grid,h,bridge)
    clearance(grid,strip,h,bridge)
    terrain_grid,seams=tiles(grid,lo,hi,True)
    gaps=clearance(terrain_grid,strip,h,bridge,False)
    print('Clearance',gaps,flush=True)
    assert gaps['penetrations']==0
    verts,indices=gltf(OUT,c,strip,h,lo,0,len(h))
    print('Road',verts,indices,flush=True)
    with (OUT/'Rails.bin').open('wb') as f:
        for rail in rails:
            f.write(struct.pack('<i',len(rail)))
            (rail-np.r_[ORIGIN,lo])[:,[0,2,1]].astype('<f4').tofile(f)
    loc=c['p']-ORIGIN
    table=np.c_[loc[:,0],h[:,COLS//2]-lo,loc[:,1],s,bank,c['w'],bridge.astype(float)]
    table.astype('<f4').tofile(OUT/'Center.bin')
    np.savetxt(OUT/'Center.csv',np.c_[table,c['way'],cnt],fmt=['%.4f']*6+['%d']*3,delimiter=',',comments='',header='x_east,y_up,z_north,distance_m,bank_deg,width_m,bridge_zone,osm_way,returns')
    footprint,builds=houses(OUT,lo)
    cloud=scatter(lo,OUT,c,footprint)
    info=dict(credits=credits,epsg=25832,easting=int(ORIGIN[0]),northing=int(ORIGIN[1]),low=lo,high=hi,
        width=int(SIZE[0]),depth=int(SIZE[1]),tileX=7,tileZ=6,resolution=RES+1,stations=len(s),names=c['labels'],
        roadVertices=verts,roadIndices=indices,buildings=builds,railRuns=len(rails),railLength=sum(len(x)-1 for x in rails),seams=seams,
        lidarTiles=num,osmVersion=c['version'],members=c['memberCount'],planLength=c['length'],**stats,**gaps,**cloud)
    (OUT/'World.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf8')
    print('Finished',info['lidarTiles'],info['trees'],info['railLength'],flush=True)
if __name__=='__main__':export('--pilot' in sys.argv,'--preview' in sys.argv)
