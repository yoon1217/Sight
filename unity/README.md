# Unity

No Unity editor is installed here, and no Quest build has been made. The shader and the C# file have not been compiled.

`Assets/Shaders/ColorSightCamera.shader` samples `_MainTex` and runs the same IEC decode, Machado matrix, and Fidaner shift as the PC engine. The numbers come from:

```powershell
.\.venv\Scripts\python.exe -m colorsight shader-uniforms --profile samples\profiles\deutan.json --output output\deutan_uniforms.json
```

`Assets/Scripts/ColorSightMaterialSetup.cs` loads that JSON onto a material and can assign a texture. It does not call `PassthroughCameraAccess`. A camera texture is not the system passthrough view.

Read `docs/xr_feasibility.md` before treating this folder as a headset integration.
