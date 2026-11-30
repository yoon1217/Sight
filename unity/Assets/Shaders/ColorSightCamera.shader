// Camera-texture recolor shader.
//
// NOT COMPILED IN UNITY. NOT RUN ON A QUEST.
// Samples _MainTex and runs ColorSightTransform.hlsl.
// _MainTex is whatever texture a later script assigns. This file does not
// read a headset camera, and a camera texture is not full-FOV replacement.
//
// Mode: 0 original, 1 simulate, 2 correct.
// Each _SimRow / _ShiftRow is one row of the matrix from `colorsight shader-uniforms`.
// float3x3(row0, row1, row2) follows the HLSL row constructor. That constructor
// has not been executed on a GPU.

Shader "ColorSight/CameraRecolor"
{
    Properties
    {
        _MainTex ("Camera texture", 2D) = "white" {}
        _SimRow0 ("Simulation row 0", Vector) = (1, 0, 0, 0)
        _SimRow1 ("Simulation row 1", Vector) = (0, 1, 0, 0)
        _SimRow2 ("Simulation row 2", Vector) = (0, 0, 1, 0)
        _ShiftRow0 ("Shift row 0", Vector) = (1, 0, 0, 0)
        _ShiftRow1 ("Shift row 1", Vector) = (0, 1, 0, 0)
        _ShiftRow2 ("Shift row 2", Vector) = (0, 0, 1, 0)
        _Strength ("Strength 0..1", Range(0, 1)) = 1
        _Mode ("Mode 0 original, 1 simulate, 2 correct", Float) = 2
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" }
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            #include "ColorSightTransform.hlsl"

            sampler2D _MainTex;
            float4 _SimRow0;
            float4 _SimRow1;
            float4 _SimRow2;
            float4 _ShiftRow0;
            float4 _ShiftRow1;
            float4 _ShiftRow2;
            float _Strength;
            float _Mode;

            struct appdata
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct v2f
            {
                float4 position : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            v2f vert(appdata input)
            {
                v2f output;
                output.position = UnityObjectToClipPos(input.vertex);
                output.uv = input.uv;
                return output;
            }

            float4 frag(v2f input) : SV_Target
            {
                float3 rgb = tex2D(_MainTex, input.uv).rgb;
                if (_Mode < 0.5)
                    return float4(rgb, 1.0);

                float3x3 simulation = float3x3(_SimRow0.xyz, _SimRow1.xyz, _SimRow2.xyz);
                if (_Mode < 1.5)
                    return float4(ColorSightSimulate(rgb, simulation), 1.0);

                float3x3 shift = float3x3(_ShiftRow0.xyz, _ShiftRow1.xyz, _ShiftRow2.xyz);
                float3 recolored = ColorSightDaltonize(rgb, simulation, shift, saturate(_Strength));
                return float4(recolored, 1.0);
            }
            ENDCG
        }
    }
}
