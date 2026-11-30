# Unity

No Unity project has been created or compiled here. Unity Hub is not required for the PC commands.

`Assets/Shaders/ColorSightTransform.hlsl` writes the PC formula in HLSL: IEC sRGB decode, one simulation matrix, the Fidaner shift, strength, clip, IEC encode. The constants are the Machado severity-1 matrices and the three shift matrices. Other severities would be uploaded as uniforms from the same table as `src/colorsight/core/matrices.py`.

That file has not been compiled. It does not sample a passthrough texture. `Assets/Scripts/` intentionally has no C# camera bridge, because `PassthroughCameraAccess` cannot be compiled or run in this folder.

Read `docs/xr_feasibility.md` before treating a camera texture as a full-field display.
