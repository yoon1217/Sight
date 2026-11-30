using System;
using UnityEngine;

namespace ColorSight.XR
{
    // Applies a `colorsight shader-uniforms` JSON file to a material.
    // This script has not been compiled. It does not reference the Meta SDK.
    // Assigning a Texture to _MainTex is not Quest passthrough, and it is not
    // a replacement of the system passthrough view.
    [Serializable]
    public class ColorSightUniformData
    {
        public float[] sim;
        public float[] shift;
        public float strength;
        public int mode;
    }

    public static class ColorSightMaterialSetup
    {
        public static ColorSightUniformData FromJson(string json)
        {
            if (string.IsNullOrEmpty(json))
                throw new ArgumentException("Uniform JSON is empty.", nameof(json));
            ColorSightUniformData data = JsonUtility.FromJson<ColorSightUniformData>(json);
            if (data == null)
                throw new ArgumentException("Uniform JSON did not parse.", nameof(json));
            return data;
        }

        public static void Apply(Material material, ColorSightUniformData data)
        {
            if (material == null)
                throw new ArgumentNullException(nameof(material));
            if (data == null)
                throw new ArgumentNullException(nameof(data));
            if (data.sim == null || data.sim.Length != 9)
                throw new ArgumentException("sim must contain 9 row-major floats.");
            if (data.shift == null || data.shift.Length != 9)
                throw new ArgumentException("shift must contain 9 row-major floats.");

            material.SetVector("_SimRow0", Row(data.sim, 0));
            material.SetVector("_SimRow1", Row(data.sim, 3));
            material.SetVector("_SimRow2", Row(data.sim, 6));
            material.SetVector("_ShiftRow0", Row(data.shift, 0));
            material.SetVector("_ShiftRow1", Row(data.shift, 3));
            material.SetVector("_ShiftRow2", Row(data.shift, 6));
            material.SetFloat("_Strength", Mathf.Clamp01(data.strength));
            material.SetFloat("_Mode", data.mode);
        }

        public static void SetCameraTexture(Material material, Texture texture)
        {
            if (material == null)
                throw new ArgumentNullException(nameof(material));
            material.SetTexture("_MainTex", texture);
        }

        static Vector4 Row(float[] values, int offset)
        {
            return new Vector4(values[offset], values[offset + 1], values[offset + 2], 0f);
        }
    }

    public class ColorSightCameraRecolor : MonoBehaviour
    {
        public Material material;
        public TextAsset uniformJson;
        public Texture cameraTexture;

        void OnEnable()
        {
            if (material == null || uniformJson == null)
                return;
            ColorSightMaterialSetup.Apply(material, ColorSightMaterialSetup.FromJson(uniformJson.text));
            if (cameraTexture != null)
                ColorSightMaterialSetup.SetCameraTexture(material, cameraTexture);
        }
    }
}
