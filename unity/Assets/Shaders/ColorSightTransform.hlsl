// ColorSight XR linear-light daltonization kernel.
//
// NOT COMPILED. NOT TESTED IN UNITY. NOT CONNECTED TO PASSTHROUGH.
// This file copies the PC math so a later port does not invent a second formula.
// A Quest build has not been made. Camera texture access is not full-FOV replacement.
//
// Pipeline, matching src/colorsight:
//   1. Decode sRGB with IEC 61966-2-1.
//   2. simulated = SimMatrix * linear
//   3. corrected = linear + Strength * (ShiftMatrix * (linear - simulated))
//   4. Clip to [0, 1], then encode sRGB.
//
// SimMatrix is a Machado, Oliveira, and Fernandes (2009) matrix in linear RGB.
// The constants below are the authors' severity 1.0 matrices. Other severities
// must be uploaded from the same table as src/colorsight/core/matrices.py.
// ShiftMatrix is Fidaner, Lin, and Ozguven (2005). Strength is 0..1 and does
// not replace the 0.7 weight inside ShiftMatrix.
//
// HLSL float3x3(row0, row1, row2) is constructed by rows.
// mul(M, column) applies that matrix. This convention has not been executed on a GPU.

#ifndef COLORSIGHT_TRANSFORM_INCLUDED
#define COLORSIGHT_TRANSFORM_INCLUDED

static const float3x3 ColorSightProtanSeverity1 = float3x3(
    float3(0.152286, 1.052583, -0.204868),
    float3(0.114503, 0.786281, 0.099216),
    float3(-0.003882, -0.048116, 1.051998)
);

static const float3x3 ColorSightDeutanSeverity1 = float3x3(
    float3(0.367322, 0.860646, -0.227968),
    float3(0.280085, 0.672501, 0.047413),
    float3(-0.011820, 0.042940, 0.968881)
);

static const float3x3 ColorSightTritanSeverity1 = float3x3(
    float3(1.255528, -0.076749, -0.178779),
    float3(-0.078411, 0.930809, 0.147602),
    float3(0.004733, 0.691367, 0.303900)
);

static const float3x3 ColorSightProtanShift = float3x3(
    float3(0.0, 0.0, 0.0),
    float3(0.7, 1.0, 0.0),
    float3(0.7, 0.0, 1.0)
);

static const float3x3 ColorSightDeutanShift = float3x3(
    float3(1.0, 0.7, 0.0),
    float3(0.0, 0.0, 0.0),
    float3(0.0, 0.7, 1.0)
);

static const float3x3 ColorSightTritanShift = float3x3(
    float3(1.0, 0.0, 0.7),
    float3(0.0, 1.0, 0.7),
    float3(0.0, 0.0, 0.0)
);

float ColorSightSrgbToLinear1(float encoded)
{
    if (encoded <= 0.04045)
        return encoded / 12.92;
    return pow((encoded + 0.055) / 1.055, 2.4);
}

float ColorSightLinearToSrgb1(float linear)
{
    if (linear <= 0.0031308)
        return linear * 12.92;
    return 1.055 * pow(linear, 1.0 / 2.4) - 0.055;
}

float3 ColorSightSrgbToLinear(float3 encoded)
{
    return float3(
        ColorSightSrgbToLinear1(encoded.r),
        ColorSightSrgbToLinear1(encoded.g),
        ColorSightSrgbToLinear1(encoded.b));
}

float3 ColorSightLinearToSrgb(float3 linear)
{
    return float3(
        ColorSightLinearToSrgb1(linear.r),
        ColorSightLinearToSrgb1(linear.g),
        ColorSightLinearToSrgb1(linear.b));
}

float3 ColorSightSimulate(float3 encodedSrgb, float3x3 simMatrix)
{
    float3 linear = ColorSightSrgbToLinear(saturate(encodedSrgb));
    float3 simulated = saturate(mul(simMatrix, linear));
    return ColorSightLinearToSrgb(simulated);
}

float3 ColorSightDaltonize(float3 encodedSrgb, float3x3 simMatrix, float3x3 shiftMatrix, float strength)
{
    float3 linear = ColorSightSrgbToLinear(saturate(encodedSrgb));
    float3 simulated = mul(simMatrix, linear);
    float3 error = linear - simulated;
    float3 corrected = linear + strength * mul(shiftMatrix, error);
    corrected = saturate(corrected);
    return ColorSightLinearToSrgb(corrected);
}

#endif
