using System;
using System.IO;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

[Serializable] public class Bend { public string name; public int index; }
[Serializable] public class Survey {
    public int width,depth,tileX,tileZ,resolution,stations,roadVertices,roadIndices,lidarTiles;
    public float low,high,length3d,minCenter,maxCenter;
    public string credits;
    public Bend[] names;
}
public sealed class RingViewer : MonoBehaviour {
    public Survey survey;
    public Camera eye;
    public GameObject[] groups;
    public TextAsset samples;
    public LineRenderer trace;
    public Vector3[] path;
    float[] odometer,camber;
    int current,mode=1;
    float distance,roll,speed=24,altitude=9,pitch,yaw;
    bool paused=true,interfaceOn=true,showBends=true;
    string[] layerNames={"地形与正射","赛道路面","建筑","树木","护栏","地面点 LPG","地物点 LPO","路线"};
    string[] cameraNames={"1   自由观察","2   全圈俯视","3   沿线飞行"};
    Font font;
    Texture2D profile;
    static readonly Color Ink=new Color32(13,24,30,242),Steel=new Color32(43,58,64,240),
        White=new Color32(243,246,239,255),Gray=new Color32(165,187,189,255),Gold=new Color32(255,189,62,255);
    public void ReadPath(){
        int n=survey.stations;
        path=new Vector3[n];odometer=new float[n];camber=new float[n];
        using(var reader=new BinaryReader(new MemoryStream(samples.bytes))) {
            for(int i=0;i<n;i++) {
                path[i]=new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
                odometer[i]=reader.ReadSingle();camber[i]=reader.ReadSingle();
                reader.ReadSingle();reader.ReadSingle();
            }
        }
        distance=odometer[Array.Find(survey.names,b=>b.name=="Karussell").index]+52;
    }
    void Start(){
        Application.targetFrameRate=60;
        ReadPath();
        font=Font.CreateDynamicFontFromOSFont(new[]{"Microsoft YaHei UI","Microsoft YaHei","SimHei","Arial"},17);
        SelectMode(1);
        MakeProfile();
        string[] args=Environment.GetCommandLineArgs();
        if(Array.IndexOf(args,"-ringTest")>=0)StartCoroutine(Capture());
    }
    void CheckSurface(){
        var tiles=new Terrain[survey.tileX,survey.tileZ];
        int tw=survey.width/survey.tileX,td=survey.depth/survey.tileZ;
        foreach(var tile in Terrain.activeTerrains){
            Vector3 origin=tile.transform.position;
            tiles[Mathf.RoundToInt(origin.x/tw),Mathf.RoundToInt(origin.z/td)]=tile;
        }
        var mesh=groups[1].GetComponentInChildren<MeshCollider>().sharedMesh;
        float lowest=100;
        foreach(var p in mesh.vertices){
            int x=(int)(p.x/tw),z=(int)(p.z/td);
            float floor=tiles[x,z].terrainData.GetInterpolatedHeight(p.x/tw-x,p.z/td-z);
            lowest=Mathf.Min(lowest,p.y-floor);
        }
        Debug.Log("RING_CLEARANCE vertices="+mesh.vertexCount+" min="+lowest+" terrain="+Terrain.activeTerrains.Length);
        if(lowest<=0||Terrain.activeTerrains.Length!=42)throw new InvalidDataException("Terrain validation failed");
    }
    IEnumerator Capture(){
        CheckSurface();
        var target=new RenderTexture(1600,960,24,RenderTextureFormat.ARGB32);eye.targetTexture=target;
        for(int i=0;i<4;i++){
            if(i==1){SelectMode(2);paused=true;altitude=5;}
            if(i==2){SelectMode(0);eye.transform.position=Station(distance)+new Vector3(64,95,10);
                eye.transform.LookAt(Station(distance+34));pitch=eye.transform.eulerAngles.x;yaw=eye.transform.eulerAngles.y;}
            if(i==3){groups[5].SetActive(true);groups[6].SetActive(true);groups[3].SetActive(false);}
            for(int k=0;k<12;k++)yield return null;
            yield return new WaitForEndOfFrame();
            if(groups[3].activeSelf)groups[3].GetComponent<Forest>().Draw();
            eye.Render();RenderTexture.active=target;
            var tex=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);
            tex.ReadPixels(new Rect(0,0,target.width,target.height),0,0);tex.Apply();RenderTexture.active=null;
            File.WriteAllBytes(Path.Combine(Application.dataPath,"../../Checks/view"+i+".png"),tex.EncodeToPNG());Destroy(tex);
            Debug.Log("RING_TEST "+i+" "+mode+" "+distance+" "+eye.transform.position);
        }
        SelectMode(2);distance=survey.length3d-.01f;speed=40;
        for(int k=0;k<5;k++)yield return null;
        Debug.Log("RING_WRAP distance="+distance);
        if(distance>20)Debug.LogError("Loop test failed");
        Application.Quit();
    }
    void MakeProfile(){
        profile=new Texture2D(1080,72,TextureFormat.RGBA32,false);
        var pixels=new Color32[1080*72];
        for(int x=0;x<1080;x++){
            int h=Mathf.RoundToInt((path[path.Length*x/1080].y+survey.low-survey.minCenter)/(survey.maxCenter-survey.minCenter)*64)+3;
            for(int y=0;y<=h;y++)pixels[y*1080+x]=y>h-3?new Color32(152,186,186,255):new Color32(60,86,90,185);
        }
        profile.SetPixels32(pixels);profile.Apply();
    }
    Vector3 Station(float m){
        m=Mathf.Repeat(m,survey.length3d);
        int j=Array.BinarySearch(odometer,m);
        if(j>=0)return path[j];
        j=Mathf.Max(0,~j-1);
        float next=j+1<path.Length?odometer[j+1]:survey.length3d;
        return Vector3.Lerp(path[j],path[(j+1)%path.Length],Mathf.InverseLerp(odometer[j],next,m));
    }
    void SelectMode(int next){
        bool map=mode==1;
        mode=next;
        eye.orthographic=mode==1;
        eye.clearFlags=mode==1?CameraClearFlags.SolidColor:CameraClearFlags.Skybox;
        eye.backgroundColor=new Color32(20,35,40,255);
        eye.nearClipPlane=mode==1?10f:.16f;
        eye.farClipPlane=mode==1?8500:6100;
        RenderSettings.fog=mode!=1;
        trace.widthMultiplier=mode==1?26f:.17f;
        if(mode==1){groups[7].SetActive(true);MapView();}
        else{
            if(map)groups[7].SetActive(false);
            if(mode==2||map)FlyView();
            pitch=eye.transform.eulerAngles.x;yaw=eye.transform.eulerAngles.y;
            if(pitch>180)pitch-=360;
            if(mode==2)paused=false;
        }
    }
    public void MapView(){
        eye.orthographic=true;
        eye.orthographicSize=Mathf.Max(3430f,4550f/eye.aspect);
        eye.transform.SetPositionAndRotation(new Vector3(survey.width/2f,5300,survey.depth/2f-70),Quaternion.Euler(90,0,0));
    }
    void FlyView(){
        Vector3 ahead=Station(distance+Mathf.Clamp(altitude*1.8f,9,60));
        Vector3 from=Station(distance)+Vector3.up*altitude;
        eye.transform.position=from;
        eye.transform.rotation=Quaternion.LookRotation(ahead+Vector3.up*altitude*.52f-from,Vector3.up);
    }
    int Nearest(Vector3 p){
        int j=0;float min=float.MaxValue;
        for(int i=0;i<path.Length;i+=4){
            float d=(path[i].x-p.x)*(path[i].x-p.x)+(path[i].z-p.z)*(path[i].z-p.z);
            if(d<min){min=d;j=i;}
        }
        int result=j;
        for(int i=-4;i<=4;i++){
            int k=(j+i+path.Length)%path.Length;
            float d=(path[k].x-p.x)*(path[k].x-p.x)+(path[k].z-p.z)*(path[k].z-p.z);
            if(d<min){min=d;result=k;}
        }
        return result;
    }
    void Update(){
        for(int i=0;i<3;i++)if(Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1+i)))SelectMode(i);
        if(Input.GetKeyDown(KeyCode.H))interfaceOn=!interfaceOn;
        if(Input.GetKeyDown(KeyCode.Escape))Application.Quit();
        if(Input.GetKeyDown(KeyCode.K))Karussell();
        if(Input.GetKeyDown(KeyCode.Space)){if(mode!=2)SelectMode(2);else paused=!paused;}
        float step=Time.deltaTime;
        if(mode==0){
            if(Input.GetMouseButton(1)){
                yaw+=Input.GetAxis("Mouse X")*2.3f;
                pitch=Mathf.Clamp(pitch-Input.GetAxis("Mouse Y")*2.3f,-89,89);
            }
            eye.transform.rotation=Quaternion.Euler(pitch,yaw,0);
            Vector3 move=eye.transform.forward*Input.GetAxisRaw("Vertical")+eye.transform.right*Input.GetAxisRaw("Horizontal")
                +Vector3.up*((Input.GetKey(KeyCode.E)?1:0)-(Input.GetKey(KeyCode.Q)?1:0));
            eye.transform.position+=move*step*(Input.GetKey(KeyCode.LeftShift)?100:15);
            distance=odometer[Nearest(eye.transform.position)];
        } else if(mode==1){
            MapView();
            if(Input.GetMouseButtonDown(0)){
                Vector3 p=Input.mousePosition;
                float sc=Scale;
                if(p.y>114*sc&&p.y<Screen.height-80*sc&&p.x>201*sc){
                    var world=eye.ScreenToWorldPoint(p);
                    distance=odometer[Nearest(world)];
                }
            }
        } else {
            if(!paused)distance=Mathf.Repeat(distance+speed*step,survey.length3d);
            altitude=Mathf.Clamp(altitude+Input.mouseScrollDelta.y*1.4f,2.3f,105);
            if(Input.GetKey(KeyCode.RightArrow))distance=Mathf.Repeat(distance+60*step,survey.length3d);
            if(Input.GetKey(KeyCode.LeftArrow))distance=Mathf.Repeat(distance-60*step,survey.length3d);
            FlyView();
        }
        int sample=Array.BinarySearch(odometer,distance);
        current=sample>=0?sample:Mathf.Max(0,~sample-1);
        roll=camber[current];
    }
    void Karussell(){
        distance=odometer[Array.Find(survey.names,b=>b.name=="Karussell").index]+34;
        altitude=5;SelectMode(2);paused=true;
    }
    float Scale=>Mathf.Max(.42f,Mathf.Min(Screen.width/1380f,Screen.height/780f));
    void Box(Rect r,Color col){
        GUI.color=col;GUI.DrawTexture(r,Texture2D.whiteTexture);GUI.color=Color.white;
    }
    void Label(Rect r,string s,int size,Color col,bool bold=false,TextAnchor anchor=TextAnchor.MiddleLeft){
        var style=new GUIStyle(GUI.skin.label){font=font,fontSize=size,alignment=anchor,fontStyle=bold?FontStyle.Bold:FontStyle.Normal,wordWrap=false,clipping=TextClipping.Clip};
        style.normal.textColor=col;GUI.Label(r,s,style);
    }
    bool Button(Rect r,string s,bool selected=false){
        bool hover=r.Contains(Event.current.mousePosition);
        Box(r,selected?Gold:hover?new Color32(70,93,96,255):Steel);
        Label(r,s,15,selected?Ink:White,true,TextAnchor.MiddleCenter);
        return GUI.Button(r,GUIContent.none,GUIStyle.none);
    }
    void OnGUI(){
        if(!interfaceOn||!profile)return;
        float sc=Scale,W=Screen.width/sc,H=Screen.height/sc;
        GUI.matrix=Matrix4x4.Scale(new Vector3(sc,sc,1));
        Box(new Rect(0,0,W,72),Ink);Box(new Rect(25,19,5,34),Gold);
        Label(new Rect(42,9,370,32),"NORDSCHLEIFE",23,White,true);
        Label(new Rect(42,39,355,22),"纽博格林北环     /     "+(survey.length3d/1000).ToString("F3")+" KM",13,Gray);
        for(int i=0;i<3;i++)if(Button(new Rect(W/2-192+130*i,17,123,38),cameraNames[i],mode==i))SelectMode(i);
        if(Button(new Rect(W-213,17,190,38),"K    Karussell    ↗"))Karussell();
        Box(new Rect(22,94,166,343),Ink);
        Label(new Rect(37,103,130,29),"场景图层",16,White,true);
        for(int i=0;i<9;i++){
            bool on=i==8?showBends:groups[i].activeSelf;
            Rect rect=new Rect(30,137+32*i,150,31);
            if(rect.Contains(Event.current.mousePosition))Box(rect,Steel);
            Box(new Rect(40,rect.y+11,9,9),on?Gold:Steel);
            Label(new Rect(59,rect.y,124,31),i==8?"弯道名":layerNames[i],15,on?White:Gray);
            if(GUI.Button(rect,GUIContent.none,GUIStyle.none)){
                if(i==8)showBends=!on;else groups[i].SetActive(!on);
            }
        }
        string bend="";
        var used=new List<Rect>();
        foreach(var b in survey.names){
            if(b.index<=current)bend=b.name;
            if(!showBends)continue;
            Vector3 p=eye.WorldToScreenPoint(path[b.index]+Vector3.up*7);
            if(p.z<0||(mode!=1&&p.z>510))continue;
            float x=p.x/sc,y=H-p.y/sc;
            if(x<211||x>W-25||y<111||y>H-120)continue;
            float width=Mathf.Clamp(b.name.Length*8.2f+18,48,197);
            Rect tag=new Rect(x-width/2,y-29,width,23);
            if(used.Exists(other=>tag.Overlaps(other)))continue;
            used.Add(tag);Box(tag,Ink);
            Label(tag,b.name,13,White,false,TextAnchor.MiddleCenter);
            Box(new Rect(x-2,y-2,5,5),Gold);
        }
        if(mode==1){
            Vector3 p=eye.WorldToScreenPoint(Station(distance));
            var r=new Rect(p.x/sc-7,H-p.y/sc-7,14,14);
            Box(r,Ink);Box(new Rect(r.x+3,r.y+3,8,8),Gold);
            Label(new Rect(W-106,90,83,38),"↑   N",20,White,true,TextAnchor.MiddleCenter);
        }
        Box(new Rect(0,H-112,W,112),Ink);
        Label(new Rect(23,H-104,300,29),bend,19,Gold,true);
        Label(new Rect(23,H-76,330,31),$"{distance/1000:F3} km    {path[current].y+survey.low:F1} m    {roll:+0.0;-0.0;0.0}°",17,White,true);
        Rect graph=new Rect(337,H-97,W-695,52);
        GUI.DrawTexture(graph,profile);
        float pos=graph.x+graph.width*distance/survey.length3d;
        Box(new Rect(pos-1,H-98,3,57),Gold);
        if(graph.Contains(Event.current.mousePosition)&&(Event.current.type==EventType.MouseDown||Event.current.type==EventType.MouseDrag)){
            distance=(Event.current.mousePosition.x-graph.x)/graph.width*survey.length3d;
            if(mode==0){SelectMode(2);paused=true;}
        }
        if(mode==2){
            if(Button(new Rect(W-327,H-92,92,39),paused?"继续飞行":"暂停",true))paused=!paused;
            if(Button(new Rect(W-228,H-92,40,39),"−"))speed=Mathf.Max(4,speed-4);
            Label(new Rect(W-185,H-92,111,39),$"{speed*3.6f:F0} km/h",16,White,true,TextAnchor.MiddleCenter);
            if(Button(new Rect(W-69,H-92,40,39),"+"))speed=Mathf.Min(100,speed+4);
        }else Label(new Rect(W-337,H-98,311,53),mode==1?"点击赛道定位     3   开始飞行":"右键转向    WASD 移动    Q / E 升降",15,White,true,TextAnchor.MiddleRight);
        Label(new Rect(23,H-32,785,25),"拖动高程图定位     空格 播放 / 暂停     滚轮 调整飞行高度     H 隐藏界面     Esc 退出",13,Gray);
        Label(new Rect(W-585,H-32,557,25),survey.credits,13,Gray,false,TextAnchor.MiddleRight);
    }
}
