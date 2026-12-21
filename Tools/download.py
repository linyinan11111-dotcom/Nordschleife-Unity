"""Fetch the GeoShop RLP selection and OSM relation, verifying GeoShop metalinks."""
from pathlib import Path
import time, hashlib, requests, sys, json, re, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

DATA=Path('Data')
DATA.mkdir(exist_ok=True)
base='https://geobasis-rlp.de/data/'
def download(rec):
    name,url,size,digest=rec
    path=DATA/name
    partial=path.with_suffix(path.suffix+'.part')
    def valid(p):
        return p.exists() and p.stat().st_size>0 and (not size or p.stat().st_size==size) and (not digest or hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==digest)
    if valid(path):return True
    for i in range(24):
        try:
            offset=partial.stat().st_size if partial.exists() else 0
            if offset and valid(partial) and digest:
                partial.replace(path)
                return True
            if offset>=size:offset=0
            with requests.get(url,stream=True,timeout=(20,100),headers={'User-Agent':'NordschleifeUnityDemo/1.0','Range':f'bytes={offset}-'} if offset else {'User-Agent':'NordschleifeUnityDemo/1.0'}) as r:
                r.raise_for_status()
                with partial.open('ab' if r.status_code==206 else 'wb') as f:
                    for b in r.iter_content(262144): f.write(b)
            if not valid(partial):raise ValueError(f'Check failed: {partial.stat().st_size}/{size}')
            partial.replace(path)
            print('OK',name,path.stat().st_size,flush=True)
            return True
        except Exception as e:
            print('Retry',name,str(e)[:190],flush=True)
            time.sleep(min(35,2+i*2))
    return False

def plan():
    url='https://api.openstreetmap.org/api/0.6/relation/38566/full.json'
    if not download(('route.json',url,0,'')): raise RuntimeError(url)
    catalogs={'dgm':'dgm1/current/meta4/dgm1_tif_','dop':'dop20rgb/current/meta4/dop20rgb_jp2_','lidar':'las/current/meta4/las_las_','build':'geb3dlo/current/meta4/geb3dlo_gml_'}
    xys={}
    for ext,step in [('tif',1),('laz',1),('jp2',2),('j2w',2),('gml',2)]:
        xys[ext]={(x,y) for x in range(351//step*step,359,step) for y in range(5577//step*step,5584,step)}
    records={}
    for county in ('07131','07137','07233','07135'):
        jobs=[(k+('' if county=='07131' else county)+'.meta4',base+path+county+'.meta4',0,'') for k,path in catalogs.items() if county in ('07131','07137') or k in ('dgm','lidar')]
        if not all(ThreadPoolExecutor(4).map(download,jobs)):raise RuntimeError('Metalink')
        for name,*_ in jobs:
            for f in ET.parse(DATA/name).findall('{*}file'):
                m=re.search(r'_32_(\d+)_(\d+)_.*\.(\w+)$',f.get('name'))
                if not m:continue
                x,y,ext=m.groups()
                if (int(x),int(y)) not in xys.get(ext,()):continue
                out=f'{x}_{y}.{ext}'
                records[out]=(out,f.findtext('{*}url'),int(f.findtext('{*}size')),f.findtext('{*}hash'))
    for ext,pairs in xys.items():
        print(ext,round(sum(v[2] for k,v in records.items() if k.endswith(ext))/1e6),'MB','missing:',[p for p in pairs if '%s_%s.'%p+ext not in records])
    (DATA/'sources.json').write_text(json.dumps(records,indent=1))
    return records

def priority(name):
    ext=name.split('.')[-1]
    x,y=map(int,name.split('.')[0].split('_'))
    near=(x-356)**2+(y-5581)**2
    phase=0 if x==356 and 5580<=y<=5582 else (1 if ext in ('tif','j2w','gml') else (2 if ext=='jp2' else 3))
    if phase==3 and (x,y) in corridor:phase=2.5
    return phase,near
if __name__=='__main__':
    from circuit import circuit
    corridor=set(map(tuple,circuit()['p']//1000))
    records=plan()
    names=sorted(records,key=priority)
    if 'pilot' in sys.argv:names=[n for n in names if priority(n)[0]==0]
    ok=list(ThreadPoolExecutor(10).map(download,[records[k] for k in names]))
    failed=[n for n,done in zip(names,ok) if not done]
    print('Failed',failed)
    sys.exit(bool(failed))


