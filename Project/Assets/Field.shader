Shader "Ring/Field"
{
    Properties
    {
        [MainTexture] _BaseMap ("Surface", 2D) = "white" {}
        _Gain ("Exposure", Float) = 1
        _Grain ("Road grain", Float) = 0
        _Flat ("Unlit", Range(0,1)) = 0
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" }
        Pass
        {
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_instancing
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            struct InData {
                float3 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float4 tint : COLOR;
                float2 uv : TEXCOORD0;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Varyings {
                float4 pos : SV_POSITION;
                float2 uv : TEXCOORD0;
                float4 col : COLOR;
                half fog : TEXCOORD1;
                float3 world : TEXCOORD2;
            };
            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);
            CBUFFER_START(UnityPerMaterial)
            float _Gain;
            float _Flat;
            float _Grain;
            CBUFFER_END
            Varyings vert(InData v)
            {
                UNITY_SETUP_INSTANCE_ID(v);
                Varyings o;
                o.pos = TransformObjectToHClip(v.positionOS);
                o.uv=v.uv;
                float3 n = TransformObjectToWorldNormal(v.normalOS,false);
                Light sun=GetMainLight();
                half l=saturate(dot(n,sun.direction));
                float3 color=v.tint.rgb;
                #ifndef UNITY_COLORSPACE_GAMMA
                    color=SRGBToLinear(color);
                #endif
                o.col=float4(color * _Gain * lerp(0.53+0.65*l,1,_Flat),1);
                o.fog=ComputeFogFactor(o.pos.z);
                o.world=TransformObjectToWorld(v.positionOS);
                return o;
            }
            half4 frag(Varyings i):SV_Target
            {
                half3 col=SAMPLE_TEXTURE2D(_BaseMap,sampler_BaseMap,i.uv).rgb*i.col.rgb;
                if(_Grain>0){
                    float2 p=floor(i.world.xz*85);
                    float3 q=frac(float3(p.xyx)*float3(.1031,.1030,.0973));
                    q+=dot(q,q.yzx+33.33);
                    float detail=frac((q.x+q.y)*q.z)-.5;
                    col*=1+detail*_Grain*saturate(1-distance(i.world,_WorldSpaceCameraPos)/33);
                }
                return half4(MixFog(col,i.fog),1);
            }
            ENDHLSL
        }
    }
}
