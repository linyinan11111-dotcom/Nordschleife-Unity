Shader "Ring/SurveyPoints"
{
    Properties { _Size ("Radius",Float)=1.55 }
    SubShader {
        Tags { "RenderPipeline"="UniversalPipeline" "Queue"="Geometry+4" }
        Pass {
            Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex vert
            #pragma geometry geom
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            struct Attr { float3 pos:POSITION; half4 col:COLOR; };
            struct Vertex { float4 pos:SV_POSITION; half4 col:COLOR; };
            struct Frag { float4 pos:SV_POSITION; half4 col:COLOR; half2 delta:TEXCOORD0; };
            float _Size;
            Vertex vert(Attr i) {
                Vertex o;
                o.pos=TransformObjectToHClip(i.pos);
                o.col=i.col;
                #ifndef UNITY_COLORSPACE_GAMMA
                o.col.rgb=SRGBToLinear(o.col.rgb);
                #endif
                return o;
            }
            [maxvertexcount(4)]
            void geom(point Vertex input[1],inout TriangleStream<Frag> stream) {
                Vertex v=input[0];
                if(v.pos.w<=0 || abs(v.pos.x)>v.pos.w*1.01 || abs(v.pos.y)>v.pos.w*1.01)return;
                float extent=lerp(_Size,.72,saturate(v.pos.w/290));
                float2 scale=extent*2*v.pos.w/_ScreenParams.xy;
                for(int i=0;i<4;i++){
                    Frag o;o.pos=v.pos;
                    o.delta=float2(i%2*2-1,(i/2)*2-1);
                    o.pos.xy+=scale*o.delta;
                    o.col=half4(v.col.rgb*1.45+.016,1);
                    stream.Append(o);
                }
            }
            half4 frag(Frag i):SV_Target {
                clip(1-dot(i.delta,i.delta));
                return i.col;
            }
            ENDHLSL
        }
    }
}
