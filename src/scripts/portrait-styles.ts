import { aperture, deform } from './portrait-shaders.ts';

/** Ways to draw the head. `dots` is the stippled point cloud; the others shade the solid scan mesh. */
export type PortraitStyle = 'dots' | 'plaster' | 'ink' | 'photo';
export const PORTRAIT_STYLES: PortraitStyle[] = ['dots', 'plaster', 'ink', 'photo'];
export const STYLE_CODE: Record<PortraitStyle, number> = { dots: 0, plaster: 1, ink: 2, photo: 3 };

export function parseStyle(value: string | null | undefined): PortraitStyle {
  return PORTRAIT_STYLES.includes(value as PortraitStyle) ? value as PortraitStyle : 'dots';
}

// The solid mesh uses the same jaw, lip, and brow deformation as the stipples,
// so every style speaks and emotes the same way.
export const meshVertex = /* glsl */ `
  attribute vec4 shading;   // texture luminance, ambient occlusion, neck fade
  varying vec3 portraitPosition;
  varying vec3 headPosition;
  varying vec3 viewNormal;
  varying vec3 viewPosition;
  varying vec2 vUv;
  varying vec3 vShade;
  ${deform}
  void main() {
    vec3 p = speak(position);
    portraitPosition = p;
    headPosition = p;
    vUv = uv;
    vShade = shading.xyz;
    viewNormal = normalize(normalMatrix * normal);
    vec4 mv = modelViewMatrix * vec4(p, 1.);
    viewPosition = mv.xyz;
    gl_Position = projectionMatrix * mv;
  }
`;

export const meshFragment = /* glsl */ `
  uniform int style;
  uniform sampler2D map;
  uniform float pixelRatio;
  uniform float pointScale;
  varying vec3 headPosition;
  varying vec3 viewNormal;
  varying vec3 viewPosition;
  varying vec2 vUv;
  varying vec3 vShade;
  ${aperture}

  // Anti-aliased line of a repeating pattern: 1 on the line, 0 between lines.
  float hatch(float coordinate, float width) {
    float f = abs(fract(coordinate) - .5);
    float w = fwidth(coordinate);
    return 1. - smoothstep(width - w, width + w, .5 - f);
  }

  void main() {
    if (insideMouth()) discard;
    vec3 n = normalize(viewNormal);
    if (!gl_FrontFacing) n = -n;
    vec3 v = normalize(-viewPosition);
    float ao = vShade.y;
    float fade = vShade.z;
    vec3 key = normalize(vec3(-.45, .6, .9));
    float diffuse = max(dot(n, key), 0.);
    float fill = .5 + .5 * n.y;              // sky above, floor below
    float rim = pow(1. - max(dot(n, v), 0.), 3.);
    vec3 color;

    if (style == 1) {
      // Plaster: warm white cast, soft key light, sky fill, occlusion in the creases.
      vec3 albedo = vec3(.94, .92, .88);
      float occlusion = pow(ao, 1.6);
      vec3 light = vec3(1., .98, .95) * diffuse * .72 + vec3(.86, .89, .95) * fill * .38 * occlusion + .06;
      vec3 h = normalize(key + v);
      float sheen = pow(max(dot(n, h), 0.), 24.) * .06;
      color = albedo * light * mix(.55, 1., occlusion) + sheen + rim * .05;
      if (!gl_FrontFacing) color *= .55;
    } else if (style == 2) {
      // Ink: object-space hatching, so lines stay on the skin as the head turns.
      // Darker tone adds more line directions; hair keeps its darkness from the texture.
      float light = diffuse * .7 + fill * .3 + .12;
      float tone = clamp(light * mix(.6, 1., pow(ao, 1.5)) * mix(.4, 1.15, smoothstep(.1, .5, vShade.x)), 0., 1.);
      if (!gl_FrontFacing) tone *= .4;
      // About six device pixels between lines at any canvas size (pointScale is CSS px per unit / 180).
      vec3 q = headPosition * pointScale * 180. * pixelRatio / 6.;
      float ink = 0.;
      ink = max(ink, hatch(q.y + q.x * .35, .08 + .22 * (1. - smoothstep(.55, .95, tone))) * (1. - smoothstep(.72, .92, tone)));
      ink = max(ink, hatch(q.y * .7 - q.x * .75 + q.z * .2, .12 + .2 * (1. - smoothstep(.3, .65, tone))) * (1. - smoothstep(.45, .65, tone)));
      ink = max(ink, hatch(q.x + q.z * .4, .15 + .2 * (1. - smoothstep(.1, .4, tone))) * (1. - smoothstep(.22, .4, tone)));
      // Contour: a pen line where the surface turns away from the viewer.
      float contour = 1. - smoothstep(.12, .3, dot(n, v));
      ink = max(ink, contour * .95);
      color = vec3(mix(1., .07, ink));
    } else {
      // Photo: the scan's own colour, which already holds soft studio light.
      // Only a little modelling is added so the shape reads as the head turns.
      vec3 albedo = texture2D(map, vUv).rgb;
      float shade = mix(.82, 1.06, diffuse) * mix(.8, 1., ao);
      color = albedo * shade + rim * .04;
      if (!gl_FrontFacing) color *= .35;
    }
    // Fade the neck to the white page.
    color = mix(vec3(1.), color, fade);
    gl_FragColor = vec4(color, 1.);
  }
`;
