# Architecture

ColorSight XR's PC slice is a color transform with replaceable inputs. The transform does not know whether a frame came from a file, a webcam, or, later, a headset camera.

## What runs today

```
image / video / webcam / calibrate
        |
        |  RGB uint8   (OpenCV's BGR is converted at this boundary)
        v
process_frame
        |
        |  severity 0 or strength 0: return the original pixels
        |  otherwise:
        |     sRGB code -> linear light   (IEC 61966-2-1 lookup)
        |     Machado 3x3 simulation
        |     optional Fidaner error shift, scaled by strength
        |     clip to [0, 1], encode sRGB
        v
RGB uint8 + process_ms
        |
        +-- file writer
        +-- preview window
```

`process_ms` is only the color work. Reading a file, writing a file, composing the three-panel strip, and drawing the HUD are outside it.

## Modules

| Path | Role |
| --- | --- |
| `src/colorsight/core/` | Matrices, sRGB, simulation, daltonization, one-frame processing. No files and no windows. |
| `src/colorsight/input/` | Image, video, and webcam adapters. Failures raise `InputError` or `WebcamUnavailableError`. |
| `src/colorsight/output/` | Comparison strip, HUD, video writer, generated color chart. |
| `src/colorsight/profiles/` | JSON profile. Type, severity percent, strength percent. |
| `src/colorsight/calibrate/` | Display self-match for those two percents. Not a clinical test. |
| `src/colorsight/benchmarks/` | Repeat timing and model-distance checks. |
| `src/colorsight/app.py` | Command line. |
| `unity/Assets/Shaders/ColorSightTransform.hlsl` | The same formula written for a later shader. Not compiled. |

`FrameReader` in the webcam module is the seam a future binocular source would implement. There is no Quest implementation of it.

## Modes

| Mode | Pixels returned |
| --- | --- |
| `original` | Input, untouched |
| `simulate` | Machado simulation |
| `correct` | Daltonization |
| `compare` | Caller places original, simulation, and recoloring side by side |

Severity is the Machado parameter. 0 is the identity matrix. 100 is the authors' dichromacy matrix. Values between the published 0.1 steps are linearly interpolated, which is the approximation those authors describe. Strength scales the added Fidaner term from 0 to 1. It does not replace the 0.7 inside that matrix, and it is not a clinical dose.

A 0% severity or a 0% strength skips the matrix and returns the same bytes. The picture is not re-encoded, so gamma rounding cannot change it.

## Clipping

Machado's matrices, and the error shift, can leave the sRGB cube. Negative values would break the gamma power, so the display value is clipped to [0, 1] before encoding. The error used for daltonization is the unclipped simulation, so clipping does not erase the lost-contrast signal before it is shifted. Image mode reports the fraction of pixels that were outside the cube. Video and webcam still clip, and they skip the counting pass because that pass is extra bandwidth.

## What this split is for

The CPU function is a pure frame transform so the HLSL kernel can use the same order: decode, one 3x3 simulation, one 3x3 shift, strength, clip, encode. A headset camera, if it becomes available, should feed that kernel. It should not grow a second, undocumented color formula.

## Shader contract

`colorsight shader-uniforms` writes the Machado matrix for the profile's severity, the Fidaner shift, strength in 0..1, and a mode integer: 0 original, 1 simulate, 2 correct. `ColorSightCamera.shader` samples `_MainTex` with those values. `compare` stays a CPU layout and is not a shader mode.

`shade_like_gpu` runs that per-pixel order with the IEC formula. On the synthetic frames covered by the tests it stays within one 8-bit code of `process_frame`.

`colorsight image --gpu` runs the same order on this PC's OpenGL device, including texture upload and readback. Video and webcam use that path by default and write or show every frame they read. `--cpu` keeps the same frames on the CPU path. The measured 720p time is in `docs/development_log.md`. That device is not the Quest GPU, and the Unity shader file is still uncompiled.
