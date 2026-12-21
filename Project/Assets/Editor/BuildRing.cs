using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Object=UnityEngine.Object;

public static class BuildRing {
    const string Root="Assets/Survey/", ScenePath="Assets/Nordschleife.unity";
    static string InputPath(string name)=>Path.GetFullPath(Path.Combine(Application.dataPath,"../../Bake",name));
    static T Keep<T>(T asset,string name) where T:Object{
        asset.name=name;
        AssetDatabase.CreateAsset(asset,Root+name+".asset");
        return asset;
    }
    static TextAsset Stream(string name) {
        var path=Root+name+".bytes";
        File.Copy(InputPath(name+".bin"),path,true);
        AssetDatabase.ImportAsset(path,ImportAssetOptions.ForceSynchronousImport);
        return AssetDatabase.LoadAssetAtPath<TextAsset>(path);
    }
    static Material Paint(string name,float gain=1,float flat=0,Texture tex=null){
        var material=new Material(Shader.Find("Ring/Field"));
        if(name=="Tarmac")material.SetFloat("_Grain",.33f);
        material.SetFloat("_Gain",gain);material.SetFloat("_Flat",flat);
        if(tex)material.SetTexture("_BaseMap",tex);
        return Keep(material,name);
    }
    static void Pipeline(){
        var renderer=Object.Instantiate(AssetDatabase.LoadAssetAtPath<UniversalRendererData>("Packages/com.unity.render-pipelines.universal/Runtime/Data/UniversalRendererData.asset"));
        var asset=UniversalRenderPipelineAsset.Create(Keep(renderer,"Forward"));
        asset.msaaSampleCount=2;asset.shadowDistance=120;
        GraphicsSettings.defaultRenderPipeline=Keep(asset,"URP");
        QualitySettings.renderPipeline=asset;
        PlayerSettings.colorSpace=ColorSpace.Linear;
        PlayerSettings.companyName="Eifel Field Notes";PlayerSettings.productName="Nordschleife";
        PlayerSettings.fullScreenMode=FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth=1440;PlayerSettings.defaultScreenHeight=900;
        PlayerSettings.resizableWindow=true;PlayerSettings.runInBackground=true;
        PlayerSettings.SetScriptingBackend(UnityEditor.Build.NamedBuildTarget.Standalone,ScriptingImplementation.Mono2x);
    }
    static Texture2D Photo(string name,bool reuse) {
        var old=AssetDatabase.LoadAssetAtPath<Texture2D>(Root+name+"RGB.asset");
        if(reuse&&old)return old;
        var tex=new Texture2D(4,4,TextureFormat.RGB24,true,false);
        var path=InputPath(name+".jpg");
        if(reuse&&File.Exists(InputPath(name+".runtime.jpg")))path=InputPath(name+".runtime.jpg");
        if(!tex.LoadImage(File.ReadAllBytes(path)))throw new IOException(path);
        tex.wrapMode=TextureWrapMode.Clamp;
        tex.anisoLevel=8;tex.filterMode=FilterMode.Trilinear;
        if(tex.width%4==0&&tex.height%4==0)EditorUtility.CompressTexture(tex,TextureFormat.DXT1,TextureCompressionQuality.Fast);
        tex.Apply(false,true);
        return Keep(tex,name+"RGB");
    }
    static void TerrainSet(Transform root,Survey info) {
        int nx=info.tileX,nz=info.tileZ,n=info.resolution;
        float width=info.width/nx,depth=info.depth/nz;
        var grid=new Terrain[nx,nz];
        var mat=Keep(new Material(Shader.Find("Universal Render Pipeline/Terrain/Lit")),"Landscape");
        for(int z=0;z<nz;z++)for(int x=0;x<nx;x++){
            string id=$"T{x}_{z}";
            var raw=File.ReadAllBytes(InputPath(id+".raw"));
            if(raw.Length!=n*n*2)throw new IOException(id);
            var h=new float[n,n];
            for(int j=0,k=0;j<n;j++)for(int i=0;i<n;i++,k+=2)
                h[j,i]=(raw[k]|(raw[k+1]<<8))/65535f;
            var layer=Keep(new TerrainLayer{diffuseTexture=Photo(id,true),tileSize=new Vector2(width,depth),smoothness=0},id+"Layer");
            var data=new TerrainData{heightmapResolution=n,size=new Vector3(width,info.high-info.low,depth),alphamapResolution=16,baseMapResolution=256};
            data.SetHeights(0,0,h);
            data.terrainLayers=new[]{layer};
            var weight=new float[16,16,1];
            for(int i=0;i<16;i++)for(int j=0;j<16;j++)weight[i,j,0]=1;
            data.SetAlphamaps(0,0,weight);
            Keep(data,id);
            var go=Terrain.CreateTerrainGameObject(data);
            go.name=id;go.transform.SetParent(root);go.transform.position=new Vector3(x*width,0,z*depth);
            var terrain=grid[x,z]=go.GetComponent<Terrain>();
            terrain.materialTemplate=mat;terrain.drawInstanced=true;terrain.heightmapPixelError=1;
            terrain.basemapDistance=12000;terrain.shadowCastingMode=ShadowCastingMode.Off;
            terrain.allowAutoConnect=false;
            if(x==nx-1)Debug.Log("Terrain row "+z);
        }
        for(int z=0;z<nz;z++)for(int x=0;x<nx;x++)
            grid[x,z].SetNeighbors(x==0?null:grid[x-1,z],z==nz-1?null:grid[x,z+1],x==nx-1?null:grid[x+1,z],z==0?null:grid[x,z-1]);
    }
    static Vector3 V(BinaryReader r)=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
    static Mesh Geometry(string id,Vector3[] p,int[] triangles,Color32[] colors,Vector2[] uv=null) {
        var mesh=new Mesh{indexFormat=IndexFormat.UInt32,vertices=p,colors32=colors};
        if(uv!=null)mesh.uv=uv;
        mesh.triangles=triangles;mesh.RecalculateNormals();mesh.RecalculateBounds();
        return Keep(mesh,id);
    }
    static void Place(Transform parent,Mesh mesh,Material paint,bool collider=false) {
        var go=new GameObject(mesh.name,typeof(MeshFilter),typeof(MeshRenderer));
        go.transform.SetParent(parent,false);
        go.GetComponent<MeshFilter>().sharedMesh=mesh;
        go.GetComponent<MeshRenderer>().sharedMaterial=paint;
        go.GetComponent<MeshRenderer>().shadowCastingMode=ShadowCastingMode.Off;
        if(collider)go.AddComponent<MeshCollider>().sharedMesh=mesh;
    }
    static void Road(Transform parent,Survey info) {
        // Tools/export.py emits the tightly packed glTF buffers in POSITION / TEXCOORD_0 / indices order.
        using(var r=new BinaryReader(File.OpenRead(InputPath("Road.bin")))){
            var p=new Vector3[info.roadVertices];var uv=new Vector2[p.Length];var t=new int[info.roadIndices];
            var edge=new List<Vector3>();var sides=new List<int>();
            for(int i=0;i<p.Length;i++){p[i]=V(r);p[i].z*=-1;}
            for(int i=0;i<p.Length;i++)uv[i]=new Vector2(r.ReadSingle(),1-r.ReadSingle());
            for(int i=0;i<t.Length;i+=3){t[i]=r.ReadInt32();t[i+2]=r.ReadInt32();t[i+1]=r.ReadInt32();}
            if(r.BaseStream.Position!=r.BaseStream.Length)throw new InvalidDataException();
            var mesh=Geometry("Road",p,t,Enumerable.Repeat((Color32)Color.white,p.Length).ToArray(),uv);
            Place(parent,mesh,Paint("Tarmac",1.13f,.55f,Photo("Road",false)),true);
            foreach(int col in new[]{0,16}) {
                int start=edge.Count;
                for(int i=col;i<p.Length;i+=17) {
                    int j=edge.Count;
                    edge.Add(p[i]);edge.Add(p[i]-Vector3.up*.32f);
                    if(j!=start&&(edge[j]-edge[j-2]).sqrMagnitude>.01f)
                        sides.AddRange(new[]{j-2,j,j-1,j-1,j,j+1});
                }
            }
            Place(parent,Geometry("Edges",edge.ToArray(),sides.ToArray(),Enumerable.Repeat(new Color32(85,84,78,255),edge.Count).ToArray()),Paint("Sidewall"));
        }
    }
    static void Buildings(Transform parent){
        using(var r=new BinaryReader(File.OpenRead(InputPath("LoD2.bin")))){
            var p=new Vector3[r.ReadInt32()];var colors=new Color32[p.Length];
            for(int i=0;i<p.Length;i++)p[i]=V(r);
            for(int i=0;i<p.Length;i++)colors[i]=new Color32(r.ReadByte(),r.ReadByte(),r.ReadByte(),r.ReadByte());
            var t=new int[(r.BaseStream.Length-r.BaseStream.Position)/4];
            for(int i=0;i<t.Length;i++)t[i]=r.ReadInt32();
            Place(parent,Geometry("LoD2",p,t,colors),Paint("Masonry"));
        }
    }
    static void Barriers(Transform parent){
        var p=new List<Vector3>();var t=new List<int>();var col=new List<Color32>();
        Action<Vector3,Vector3,Vector3,Vector3,byte> panel=(a,b,c,d,tone)=>{
            int j=p.Count;p.AddRange(new[]{a,b,c,d});
            t.AddRange(new[]{j,j+1,j+2,j+1,j+3,j+2});
            for(int i=0;i<4;i++)col.Add(new Color32(tone,tone,(byte)(tone+5),255));
        };
        using(var r=new BinaryReader(File.OpenRead(InputPath("Rails.bin")))){
            float[] heights={.34f,.43f,.51f,.59f,.69f,.77f,.84f};
            while(r.BaseStream.Position<r.BaseStream.Length){
                int count=r.ReadInt32();Vector3 last=Vector3.zero;
                for(int i=0;i<count;i++){
                    var pos=V(r);
                    if(i>0){
                        Vector3 offset=(pos-last).normalized*.07f;
                        if(i%3==1)panel(pos-offset-Vector3.up*.23f,pos+offset-Vector3.up*.23f,pos-offset+Vector3.up*.8f,pos+offset+Vector3.up*.8f,100);
                        for(int h=1;h<heights.Length;h++){
                            var lo=Vector3.up*heights[h-1];var hi=Vector3.up*heights[h];
                            panel(last+lo,pos+lo,last+hi,pos+hi,(byte)(h%2==0?185:121));
                        }
                    }
                    last=pos;
                }
            }
        }
        if(p.Count>0)Place(parent,Geometry("Guardrails",p.ToArray(),t.ToArray(),col.ToArray()),Paint("Steel",1,.75f));
    }
    static void PointLayer(Transform root,string name) {
        var mat=Keep(new Material(Shader.Find("Ring/SurveyPoints")),name+"Color");
        using(var r=new BinaryReader(File.OpenRead(InputPath(name+".bin")))){
            int part=0;
            while(r.BaseStream.Position<r.BaseStream.Length){
                int n=(int)Math.Min(250000,(r.BaseStream.Length-r.BaseStream.Position)/16);
                var p=new Vector3[n];var colors=new Color32[n];
                for(int i=0;i<n;i++){p[i]=V(r)+Vector3.up*.05f;colors[i]=new Color32(r.ReadByte(),r.ReadByte(),r.ReadByte(),r.ReadByte());}
                var mesh=new Mesh{indexFormat=IndexFormat.UInt32,vertices=p,colors32=colors};
                mesh.SetIndices(Enumerable.Range(0,n).ToArray(),MeshTopology.Points,0);
                Place(root,Keep(mesh,name+"_"+part++),mat);
            }
        }
        root.gameObject.SetActive(false);
    }
    static void Vegetation(GameObject group){
        var forest=group.AddComponent<Forest>();
        forest.inventory=Stream("Forest");
        forest.foliage=Paint("Leaves",1.16f);
        forest.foliage.enableInstancing=true;
        forest.canopies=new Mesh[4];
        for(int k=0;k<4;k++){
            var p=new List<Vector3>();var t=new List<int>();var colors=new List<Color32>();
            var random=new System.Random(600+k);
            Color32 leaf=new[]{new Color32(50,83,69,255),new Color32(70,96,66,255),new Color32(84,113,71,255),new Color32(100,128,73,255)}[k];
            Action<float,float,float,float,float,Color32> crown=(cx,cz,y0,y1,size,color)=>{
                int start=p.Count;int sides=7;
                for(int layer=0;layer<4;layer++)for(int i=0;i<sides;i++){
                    float a=2*Mathf.PI*i/sides+.22f*layer;
                    float radius=size*(new[]{.18f,1f,k%2==0?.52f:.91f,.06f})[layer]*(.78f+.32f*(float)random.NextDouble());
                    float h=Mathf.Lerp(y0,y1,new[]{0,.18f,.64f,1f}[layer])+.045f*((float)random.NextDouble()-.5f);
                    int j=p.Count;
                    p.Add(new Vector3(cx+Mathf.Cos(a)*radius,h,cz+Mathf.Sin(a)*radius));
                    float value=.57f+.15f*layer+.09f*(float)random.NextDouble();
                    colors.Add(new Color32((byte)(color.r*value),(byte)(color.g*value),(byte)(color.b*value),255));
                    if(layer==0)continue;
                    int next=start+sides*layer+(i+1)%sides;
                    t.AddRange(new[]{j-sides,j,next-sides,j,next,next-sides});
                }
            };
            crown(0,0,-.02f,.64f,.073f,new Color32(93,77,59,255));
            crown(0,0,.25f,1,1,leaf);
            crown(.34f,.18f,.20f,.79f,.62f,leaf);
            crown(-.34f,-.19f,.32f,.89f,.68f,leaf);
            forest.canopies[k]=Geometry("Canopy"+k,p.ToArray(),t.ToArray(),colors.ToArray());
        }
    }
    [MenuItem("Nordschleife/Assemble scene")]
    public static void Assemble(){
        var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        if(!AssetDatabase.IsValidFolder("Assets/Survey"))AssetDatabase.CreateFolder("Assets","Survey");
        var info=JsonUtility.FromJson<Survey>(File.ReadAllText(InputPath("World.json")));
        Pipeline();
        var rig=new GameObject("Nordschleife").AddComponent<RingViewer>();
        rig.survey=info;rig.samples=Stream("Center");rig.ReadPath();
        rig.groups=new[]{"Terrain","Track","Buildings","Trees","Barriers","LPG","LPO","Route"}.Select(n=>new GameObject(n)).ToArray();
        var group=rig.groups;
        TerrainSet(group[0].transform,info);
        Road(group[1].transform,info);Buildings(group[2].transform);
        Vegetation(group[3]);Barriers(group[4].transform);
        PointLayer(group[5].transform,"LPG");PointLayer(group[6].transform,"LPO");
        var line=rig.trace=group[7].AddComponent<LineRenderer>();
        line.sharedMaterial=Paint("Trace",1,1);
        line.startColor=line.endColor=new Color32(255,185,37,255);
        line.widthMultiplier=26;line.loop=true;line.shadowCastingMode=ShadowCastingMode.Off;
        var route=rig.path.Where((_,i)=>i%4==0).Select(v=>v+Vector3.up*.36f).ToArray();
        line.positionCount=route.Length;line.SetPositions(route);
        var sun=new GameObject("Sun").AddComponent<Light>();sun.type=LightType.Directional;
        sun.color=new Color(1,.972f,.905f);sun.intensity=1.29f;
        sun.transform.rotation=Quaternion.Euler(53,-123,0);RenderSettings.sun=sun;
        RenderSettings.ambientMode=AmbientMode.Flat;RenderSettings.ambientLight=new Color(.66f,.7f,.76f);
        RenderSettings.skybox=Keep(new Material(Shader.Find("Skybox/Procedural")),"Sky");
        RenderSettings.fogColor=new Color(.70f,.79f,.86f);RenderSettings.fogMode=FogMode.ExponentialSquared;RenderSettings.fogDensity=.00048f;
        var cam=rig.eye=new GameObject("Survey Camera").AddComponent<Camera>();
        cam.tag="MainCamera";cam.clearFlags=CameraClearFlags.Skybox;cam.nearClipPlane=10;cam.farClipPlane=8500;cam.fieldOfView=63;
        cam.GetUniversalAdditionalCameraData().renderShadows=false;
        rig.MapView();
        EditorSceneManager.SaveScene(scene,ScenePath);
        EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(ScenePath,true)};
        AssetDatabase.SaveAssets();
        Debug.Log("RING_READY terrain="+Terrain.activeTerrains.Length+" samples="+rig.path.Length+" lidar="+info.lidarTiles);
    }
    [MenuItem("Nordschleife/Build Windows demo")]
    public static void Player(){
        var dest=Path.GetFullPath(Path.Combine(Application.dataPath,"../../Demo/Nordschleife.exe"));
        Directory.CreateDirectory(Path.GetDirectoryName(dest));
        var report=BuildPipeline.BuildPlayer(new[]{ScenePath},dest,BuildTarget.StandaloneWindows64,BuildOptions.CompressWithLz4);
        if(report.summary.result!=BuildResult.Succeeded)throw new Exception("Build failed "+report.summary.result);
        Debug.Log("RING_PLAYER "+report.summary.totalSize);
    }
}
