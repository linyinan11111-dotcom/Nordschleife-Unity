from ortho import *
out=Path("Bake")
out.mkdir(exist_ok=True)
def build(x,y):
    name=out/f"T{x}_{y}.jpg"
    small=out/f"T{x}_{y}.runtime.jpg"
    if small.exists() and name.exists():return True
    try:
        patch=rect(*(ORIGIN+TILE*[x,y]),*TILE)
    except FileNotFoundError:return False
    patch.save(name,quality=94,subsampling=0)
    patch.resize((2048,2048),Image.Resampling.LANCZOS).save(small,quality=96,subsampling=0)
    print('Image',name,flush=True)
    return True
if __name__=='__main__':
    while True:
        ready=[build(x,y) for x in range(7) for y in range(6)]
        if all(ready) or '--watch' not in sys.argv:break
        time.sleep(10)
