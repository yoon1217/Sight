# Unity scripts

`ColorSightMaterialSetup.cs` reads the JSON from `colorsight shader-uniforms` and writes those rows onto a material. `SetCameraTexture` puts a `Texture` on `_MainTex`.

The script has not been compiled. Unity is not installed in the environment that added it, and the Meta SDK is not referenced. `PassthroughCameraAccess.GetTexture()` is intentionally absent. Passing some other texture into the slot is not a Quest passthrough test, and it is not full-field replacement.

See `docs/xr_feasibility.md`.
