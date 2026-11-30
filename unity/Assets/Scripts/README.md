# Unity scripts

No C# camera bridge is in this folder.

`PassthroughCameraAccess` needs the Meta MRUK package, a Quest 3 or 3S, and a project that has actually been built. None of that has been done. A script that only calls an API which cannot be compiled here would look finished without being runnable, so it is not included.

The next script, when a Quest project exists, should:

1. Request `horizonos.permission.HEADSET_CAMERA`.
2. Read `PassthroughCameraAccess.GetTexture()` after the component is playing.
3. Upload the same `SimMatrix`, `ShiftMatrix`, and `Strength` the Python profile uses.
4. Draw that texture on geometry this app owns.

That is not the same as replacing the system passthrough across the whole view. See `docs/xr_feasibility.md`.
