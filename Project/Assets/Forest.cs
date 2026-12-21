using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// Group trees spatially. The CPU only submits instanced draws inside the viewing frustum.
public sealed class Forest : MonoBehaviour
{
    public TextAsset inventory;
    public Mesh[] canopies;
    public Material foliage;
    class Grove {
        public Matrix4x4[] matrices;
        public Bounds box;
        public int species;
    }
    readonly List<Grove> groves = new List<Grove>();
    readonly Plane[] planes = new Plane[6];
    void Start() {
        byte[] bytes=inventory.bytes;
        var floats=new float[bytes.Length/4];
        System.Buffer.BlockCopy(bytes,0,floats,0,bytes.Length);
        var byCell=new Dictionary<int,List<Matrix4x4>>();
        var rng=new System.Random(38566);
        for(int i=0;i<floats.Length;i+=5) {
            Vector3 p=new Vector3(floats[i],floats[i+1],floats[i+2]);
            float h=floats[i+3],tone=floats[i+4];
            int kind=(tone>.59f?2:0)+rng.Next(2);
            int id=(((int)(p.x/115))*100+(int)(p.z/115))*4+kind;
            if(!byCell.TryGetValue(id,out var list))byCell[id]=list=new List<Matrix4x4>();
            float radius=Mathf.Clamp(h*(.12f+.12f*(float)rng.NextDouble()),1.35f,5.3f);
            list.Add(Matrix4x4.TRS(p,Quaternion.Euler(0,(float)rng.NextDouble()*360f,0),new Vector3(radius,h,radius)));
        }
        foreach(var pair in byCell) {
            var b=new Bounds(pair.Value[0].GetColumn(3),Vector3.zero);
            foreach(var m in pair.Value)b.Encapsulate((Vector3)m.GetColumn(3));
            b.Expand(new Vector3(14,100,14));
            for(int j=0;j<pair.Value.Count;j+=1023)
                groves.Add(new Grove{box=b, matrices=pair.Value.GetRange(j,Mathf.Min(1023,pair.Value.Count-j)).ToArray(),species=pair.Key%4});
        }
    }
    void LateUpdate() { Draw(); }
    public void Draw() {
        var cam=Camera.main;
        if(!cam||cam.orthographic)return;
        GeometryUtility.CalculateFrustumPlanes(cam,planes);
        Vector3 at=cam.transform.position;
        foreach(var group in groves) {
            if(group.box.SqrDistance(at)>1300*1300 || !GeometryUtility.TestPlanesAABB(planes,group.box)) continue;
            Graphics.DrawMeshInstanced(canopies[group.species],0,foliage,group.matrices,group.matrices.Length,null,
                ShadowCastingMode.Off,false,0,cam,LightProbeUsage.Off);
        }
    }
}
