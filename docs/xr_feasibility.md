# Quest feasibility

This is a reading of Meta's public docs as fetched on 2026-11-30. No Quest was connected, and no Unity project was built. Nothing in this file is a test result.

## What the current docs actually show

- Getting Started with Passthrough Camera API in Unity, last updated 2026-11-10: https://developers.meta.com/vr/documentation/unity/unity-pca-documentation/
- ShaderSample overview, last updated 2026-05-07: https://developers.meta.com/vr/documentation/unity/unity-sample-camera-shader/
- Sample repository: https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples

The documented path is `PassthroughCameraAccess` from MRUK. After the permission `horizonos.permission.HEADSET_CAMERA` is granted and the component is playing, `GetTexture()` returns a GPU texture of a headset camera. The getting-started page says to open that sample project in Unity 6000.0.66f2 or later. The shader sample lists Quest 3 or Quest 3S, and it says the XR Simulator does not support the Passthrough Camera API.

The shader sample's own description is a custom fragment shader on that camera texture, demonstrated as a water-surface effect on a plane in the scene. Stereo macros are required for the left and right views of that rendered surface. The sample prefab note on the same page configures one camera (the left camera, 1280x960), not a full-view replacement.

## What is not established

Access to a camera texture is not the same thing as replacing the system passthrough across the whole visual field. The pages above do not state that an application may repaint the default passthrough the compositor shows to both eyes. That question stays a separate technical spike. It is not assumed to be true.

This repository does not copy the sample shader. `ColorSightCamera.shader` samples a texture slot and uses the PC formula. A C# helper can upload the uniform JSON and assign a `Texture`. Neither file calls the headset camera API, neither has been compiled, and a filled texture slot is not full-field replacement.

## Risks to keep even if a texture can be shaded

| Risk | Why it is separate from "the shader runs" |
| --- | --- |
| Binocular alignment | Two eyes need two images that agree with the display's eyes. One 1280x960 camera, as in the sample prefab, is not that. |
| Field of view | The camera's field of view is not the display's field of view. A textured quad will not automatically cover natural vision. |
| Latency | A camera frame plus a shader plus compositing is a delay. The PC timing in `development_log.md` is not a headset measurement. |
| Depth | The camera is not at the eye, and a recolored image has no new depth. Passthrough already changes depth cues. A color shift can make that worse. |
| Safety | Recolored reds, greens, and yellows are a bad source for traffic lights, status LEDs, and other safety-critical colors. A wearable that a person walks in is a different product from this desktop filter. |

## PC slice without a headset

The image, video, and webcam commands do not import a Quest SDK. They run when no headset is present. A failed webcam is an error from the webcam adapter, not a failure of the color module.

## Exit criterion for a later spike

A later phase may claim camera shading only after a Quest 3 or 3S build has rendered `GetTexture()` through the ColorSight kernel on device. It may claim full-field replacement only if a documented API actually replaces the system passthrough and that build has been worn and timed. Until then the status is: not built, not worn, not timed.
