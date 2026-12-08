// Draws the painting in WebGL so the water shimmers and the clouds drift.
// masks.png holds where each moves: red = water, green = sky.

const vertex = `
attribute vec2 position;
varying vec2 uv;
void main() { uv = vec2(position.x, -position.y) * .5 + .5; gl_Position = vec4(position, 0., 1.); }`;

const fragment = `
precision mediump float;
uniform sampler2D paint;
uniform sampler2D masks;
uniform float time;
uniform vec2 size;
varying vec2 uv;
void main() {
  vec4 m = texture2D(masks, uv);
  vec2 px = 1. / size;
  // Water: slow horizontal shimmer that grows toward the viewer, like wind on a still fjord.
  float near = .35 + smoothstep(.6, 1., uv.y) * 1.3;
  float wave = sin(uv.y * 520. + time * 1.1 + sin(uv.x * 23. + time * .35) * 2.4)
             + .5 * sin(uv.y * 1310. - time * 1.7 + uv.x * 60.);
  vec2 offset = vec2(wave * 2.2 * near, sin(uv.x * 90. + time * .8) * .5 * near) * px * m.r;
  // Sky: the clouds breathe and drift a few pixels.
  offset += vec2(sin(uv.y * 9. + time * .11) * 5. + sin(time * .05) * 6., cos(uv.x * 7. + time * .09) * 2.5) * px * m.g;
  vec3 color = texture2D(paint, uv + offset).rgb;
  // A soft glint on the water where the wave crests.
  color += m.r * max(0., wave - 1.1) * .035 * near;
  gl_FragColor = vec4(color, 1.);
}`;

export interface PaintingRenderer {
  resize(width: number, height: number): void;
  draw(time: number): void;
  dispose(): void;
}

function compile(gl: WebGLRenderingContext, type: number, source: string) {
  const shader = gl.createShader(type)!;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader) ?? 'shader');
  return shader;
}

function texture(gl: WebGLRenderingContext, image: TexImageSource) {
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, image);
  // Painting sizes are not powers of two: no mipmaps, clamp at the edges.
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  return tex;
}

export function createPaintingRenderer(canvas: HTMLCanvasElement, paint: HTMLImageElement, masks: HTMLImageElement): PaintingRenderer | null {
  const gl = canvas.getContext('webgl', { antialias: false, alpha: false, premultipliedAlpha: false, preserveDrawingBuffer: false });
  if (!gl) return null;
  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, vertex));
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragment));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, 'position');
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
  gl.activeTexture(gl.TEXTURE0);
  const paintTex = texture(gl, paint);
  gl.activeTexture(gl.TEXTURE1);
  const maskTex = texture(gl, masks);
  gl.uniform1i(gl.getUniformLocation(program, 'paint'), 0);
  gl.uniform1i(gl.getUniformLocation(program, 'masks'), 1);
  gl.uniform2f(gl.getUniformLocation(program, 'size'), paint.naturalWidth, paint.naturalHeight);
  const timeUniform = gl.getUniformLocation(program, 'time');
  return {
    resize(width, height) {
      if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
      gl.viewport(0, 0, canvas.width, canvas.height);
    },
    draw(time) {
      gl.uniform1f(timeUniform, time);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    },
    dispose() {
      gl.deleteTexture(paintTex); gl.deleteTexture(maskTex); gl.deleteBuffer(buffer); gl.deleteProgram(program);
    },
  };
}
