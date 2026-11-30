"""Run the ColorSight formula on this PC's OpenGL device.

The fragment shader is the same order as `ColorSightTransform.hlsl`:
IEC sRGB decode, one matrix multiply, optional Fidaner shift, clip, encode.
It reads an uploaded frame. It does not read a Quest camera, and a matching
frame on this GPU is not a headset result.
"""

from __future__ import annotations

import time

import numpy as np

from colorsight.core.shader_contract import shader_uniforms
from colorsight.input.errors import ColorSightError
from colorsight.output.compose import compose_comparison
from colorsight.profiles.profile import Profile

_FRAGMENT = """
#version 330
uniform sampler2D image;
uniform mat3 sim_matrix;
uniform mat3 shift_matrix;
uniform float strength;
uniform int mode;
out vec4 frag_color;

float srgb_to_linear(float encoded) {
    if (encoded <= 0.04045)
        return encoded / 12.92;
    return pow((encoded + 0.055) / 1.055, 2.4);
}

float linear_to_srgb(float linear) {
    if (linear <= 0.0031308)
        return linear * 12.92;
    return 1.055 * pow(linear, 1.0 / 2.4) - 0.055;
}

vec3 decode(vec3 encoded) {
    return vec3(srgb_to_linear(encoded.r), srgb_to_linear(encoded.g), srgb_to_linear(encoded.b));
}

vec3 encode(vec3 linear) {
    return vec3(linear_to_srgb(linear.r), linear_to_srgb(linear.g), linear_to_srgb(linear.b));
}

void main() {
    // The first uploaded row is texture y = 0, and readback starts at
    // framebuffer y = 0. Sampling FragCoord directly keeps that pairing,
    // so the frame does not need a flip copy on either side.
    vec3 rgb = texelFetch(image, ivec2(gl_FragCoord.xy), 0).rgb;
    if (mode == 0) {
        frag_color = vec4(rgb, 1.0);
        return;
    }
    vec3 linear = decode(rgb);
    vec3 simulated = sim_matrix * linear;
    if (mode == 1) {
        frag_color = vec4(encode(clamp(simulated, 0.0, 1.0)), 1.0);
        return;
    }
    vec3 corrected = linear + strength * (shift_matrix * (linear - simulated));
    frag_color = vec4(encode(clamp(corrected, 0.0, 1.0)), 1.0);
}
"""

_VERTEX = """
#version 330
in vec2 in_vert;
void main() {
    gl_Position = vec4(in_vert, 0.0, 1.0);
}
"""

_QUAD = np.array([-1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0], dtype="f4")


class GpuUnavailableError(ColorSightError):
    """This PC could not open an OpenGL context for the recolor shader."""


class GpuRecolor:
    def __init__(self) -> None:
        try:
            import moderngl
        except ImportError as exc:
            raise GpuUnavailableError("moderngl이 설치되어 있지 않습니다.") from exc
        try:
            self._ctx = moderngl.create_context(standalone=True)
        except Exception as exc:
            raise GpuUnavailableError(f"OpenGL 컨텍스트를 만들지 못했습니다: {exc}") from exc
        self.renderer = str(self._ctx.info.get("GL_RENDERER", "unknown"))
        self.version = str(self._ctx.info.get("GL_VERSION", "unknown"))
        self._program = self._ctx.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self._vertices = self._ctx.buffer(_QUAD.tobytes())
        self._vao = self._ctx.vertex_array(self._program, [(self._vertices, "2f", "in_vert")])
        self._source = None
        self._target = None
        self._fbo = None
        self._size = (0, 0)
        self._uniform_key = None
        self._released = False

    def recolor(self, rgb: np.ndarray, profile: Profile, mode: str) -> tuple[np.ndarray, float]:
        if self._released:
            raise GpuUnavailableError("이미 닫힌 GPU 컨텍스트입니다.")
        if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
            raise ValueError("GPU 입력은 uint8 RGB 이어야 합니다.")
        height, width = int(rgb.shape[0]), int(rgb.shape[1])
        if width == 0 or height == 0:
            raise ValueError("비어 있는 프레임은 GPU로 처리할 수 없습니다.")
        started = time.perf_counter()
        self._ensure_size(width, height)
        self._apply_uniforms(profile, mode)
        self._source.write(np.ascontiguousarray(rgb))
        self._fbo.use()
        self._vao.render(mode=self._ctx.TRIANGLE_STRIP)
        raw = self._fbo.read(components=3, alignment=1)
        image = np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3).copy()
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return image, elapsed_ms

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        self._ctx.release()

    def _ensure_size(self, width: int, height: int) -> None:
        if self._size == (width, height):
            return
        import moderngl

        if self._source is not None:
            self._source.release()
            self._target.release()
            self._fbo.release()
        self._source = self._ctx.texture((width, height), 3)
        self._target = self._ctx.texture((width, height), 3)
        self._source.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._target.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self._fbo = self._ctx.framebuffer(color_attachments=[self._target])
        self._source.use(0)
        self._program["image"].value = 0
        self._ctx.viewport = (0, 0, width, height)
        self._size = (width, height)
        self._uniform_key = None

    def _apply_uniforms(self, profile: Profile, mode: str) -> None:
        selected = "original" if mode == "original" else mode
        key = (profile.cvd_type, float(profile.severity_percent), float(profile.strength_percent), selected)
        if key == self._uniform_key:
            return
        uniforms = shader_uniforms(profile, selected)
        self._write_matrix("sim_matrix", uniforms["sim"])
        self._write_matrix("shift_matrix", uniforms["shift"])
        self._program["strength"].value = float(uniforms["strength"])
        self._program["mode"].value = int(uniforms["mode"])
        self._uniform_key = key

    def _write_matrix(self, name: str, row_major: list[float]) -> None:
        matrix = np.asarray(row_major, dtype=np.float32).reshape(3, 3)
        # GLSL mat3 multiplies on the left and stores columns first.
        self._program[name].write(np.ascontiguousarray(matrix.T).tobytes())


_RENDERER: GpuRecolor | None = None


def get_gpu() -> GpuRecolor:
    global _RENDERER
    if _RENDERER is None or _RENDERER._released:
        _RENDERER = GpuRecolor()
    return _RENDERER


def recolor_image(rgb: np.ndarray, profile: Profile, mode: str) -> tuple[np.ndarray, float, str]:
    """Return the recolored RGB image, milliseconds, and OpenGL renderer name.

    ``compare`` draws the simulation and the recoloring, then lays them beside
    the original on the CPU. The milliseconds cover both GPU draws and that layout.
    """
    gpu = get_gpu()
    if mode == "compare":
        started = time.perf_counter()
        simulated, _ = gpu.recolor(rgb, profile, "simulate")
        corrected, _ = gpu.recolor(rgb, profile, "correct")
        image = compose_comparison(rgb, simulated, corrected)
        return image, (time.perf_counter() - started) * 1000.0, gpu.renderer
    image, elapsed_ms = gpu.recolor(rgb, profile, mode)
    return image, elapsed_ms, gpu.renderer
