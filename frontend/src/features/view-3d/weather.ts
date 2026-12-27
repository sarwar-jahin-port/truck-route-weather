import { MercatorCoordinate } from 'maplibre-gl'
import {
  DataTexture,
  DoubleSide,
  FloatType,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  BufferAttribute,
  LinearFilter,
  Mesh,
  NearestFilter,
  RedFormat,
  RGBAFormat,
  Scene,
  ShaderMaterial,
  Vector2,
  Vector3,
  Vector4,
} from 'three'

import type { Legend } from '../../api/types'
import type { Heatmap } from '../forecast-slider/heatmap'
import type { WeatherGrid } from './weatherGrid'

export type Kind = 'rain' | 'snow' | 'wind'
const KINDS: readonly Kind[] = ['rain', 'snow', 'wind']

/** How many are drawn where the weather reaches the No Travel limit. Less weather draws fewer. */
const COUNTS: Record<Kind, number> = { rain: 5200, snow: 4200, wind: 900 }
/** The box of weather that has these counts. A smaller map needs fewer. */
const FULL_BOX_PX = 1700
const KIND_NUMBER: Record<Kind, number> = { rain: 0, snow: 1, wind: 2 }

/**
 * All the work is on the graphics card. Each instance has a fixed place on the ground, looks up the
 * forecast there, and is drawn only if there is enough rain, snow or wind for it. The blend between
 * cells is the same as in the shading on the ground, and it ends where the shading ends.
 *
 * One unit is one pixel of the map at its centre: x is east, y is north and z is up.
 */
const VERTEX = /* glsl */ `
precision highp sampler2D;

uniform int uKind;
uniform float uTime;
uniform float uLimit;
uniform float uShare;
uniform float uBox;
uniform vec2 uBoxOffset;
uniform float uBoxScale;
uniform vec3 uCenter;
uniform vec2 uHeights;
uniform vec2 uViewport;
uniform sampler2D uForecast;
uniform vec4 uGrid;
uniform sampler2D uReach;
uniform vec4 uReachEdges;

attribute vec4 seed;
attribute float rank;

varying vec2 vAcross;
varying float vAlpha;
varying float vRatio;

const float PI = 3.141592653589793;

float share(float distance) {
  return 1.0 - distance * distance * (3.0 - 2.0 * distance);
}

/** Rain, snow and wind at a place in Mercator coordinates. Rain is below 0 without a forecast. */
vec4 forecastAt(vec2 place) {
  float latitude = degrees(atan(sinh(PI * (1.0 - 2.0 * place.y))));
  vec2 cell = (vec2(place.x * 360.0 - 180.0, latitude) - uGrid.xy) / uGrid.z;
  ivec2 size = textureSize(uForecast, 0);
  ivec2 corner = ivec2(floor(cell));
  vec4 sum = vec4(0.0);
  float known = 0.0;
  for (int i = 0; i < 4; i++) {
    ivec2 at = corner + ivec2(i & 1, i >> 1);
    if (any(lessThan(at, ivec2(0))) || any(greaterThanEqual(at, size))) continue;
    vec4 value = texelFetch(uForecast, at, 0);
    if (value.x < 0.0) continue;
    vec2 away = abs(cell - vec2(at));
    float weight = share(away.x) * share(away.y);
    sum += value * weight;
    known += weight;
  }
  return known < 0.5 ? vec4(-1.0, 0.0, 0.0, 0.0) : sum / known;
}

void main() {
  vAcross = position.xy;
  gl_Position = vec4(0.0, 0.0, 2.0, 1.0);

  float speed = uKind == 0 ? 0.9 : uKind == 1 ? 0.16 : 0.3;
  float turns = seed.z + uTime * speed * (0.75 + 0.5 * seed.w);
  float part = fract(turns);
  // Each fall starts at another place, so the eye finds no pattern.
  vec2 start = fract(seed.xy + floor(turns) * vec2(0.7548777, 0.5698403));
  vec2 offset = mod(start * uBox - uBoxOffset + 0.5 * uBox, uBox) - 0.5 * uBox;

  vec2 place = uCenter.xy + offset / uCenter.z;
  vec2 inReach = (place - uReachEdges.xy) / (uReachEdges.zw - uReachEdges.xy);
  if (any(lessThan(inReach, vec2(0.0))) || any(greaterThan(inReach, vec2(1.0)))) return;
  vec4 weather = forecastAt(place);
  if (weather.x < 0.0) return;
  float amount = uKind == 0 ? weather.x : uKind == 1 ? weather.y : length(weather.zw);
  // The square root keeps light rain visible, and leaves room for more up to the limit.
  float density = uKind == 2 ? amount / uLimit : sqrt(amount / uLimit);
  density = min(density, 1.0) * texture2D(uReach, inReach).r * uShare;
  if (amount <= 0.0 || rank >= density) return;

  vec3 ground = vec3(offset.x, -offset.y, 0.0) * uBoxScale;
  vec3 head;
  vec3 tail;
  float width;
  if (uKind == 2) {
    float strength = min(1.5, amount / uLimit);
    vec2 direction = weather.zw / amount;
    float len = 24.0 + 110.0 * strength;
    head = ground + vec3(direction * len * 2.0 * (part - 0.5), mix(uHeights.x, uHeights.y, seed.w));
    tail = head - vec3(direction * len, 0.0);
    width = 2.0;
    vAlpha = sin(PI * part) * (0.3 + 0.5 * strength);
  } else {
    // Rain falls faster than snow, so the same wind bends it less.
    vec2 slant = weather.zw * (uKind == 0 ? 0.008 : 0.022);
    float fallen = part * (uHeights.y - uHeights.x);
    head = ground + vec3(slant * (fallen - 0.5 * (uHeights.y - uHeights.x)), uHeights.y - fallen);
    if (uKind == 1) head.xy += 4.0 * sin(uTime * 1.3 + seed.xy * 40.0);
    tail = head - normalize(vec3(slant, -1.0)) * (uKind == 0 ? 17.0 : 0.01);
    width = uKind == 0 ? 1.7 : 3.6 + 1.6 * seed.w;
    vAlpha = smoothstep(0.0, 0.12, part) * (uKind == 0 ? 0.75 : 1.0);
  }

  vec4 clipHead = projectionMatrix * vec4(head, 1.0);
  vec4 clipTail = projectionMatrix * vec4(tail, 1.0);
  if (clipHead.w <= 0.0 || clipTail.w <= 0.0) return;
  vec2 along = (clipHead.xy / clipHead.w - clipTail.xy / clipTail.w) * uViewport;
  float len = length(along) * 0.5;
  along = len > 0.001 ? normalize(along) : vec2(0.0, -1.0);
  vec2 side = vec2(-along.y, along.x);
  vRatio = uKind == 1 ? 1.0 : 0.0;

  vec4 end = position.y > 0.0 ? clipHead : clipTail;
  // Pixels to clip space, which is two units wide.
  vec2 grow = (side * position.x + along * position.y * vRatio) * width / uViewport;
  gl_Position = end + vec4(grow * end.w, 0.0, 0.0);
}
`

const FRAGMENT = /* glsl */ `
uniform int uKind;

varying vec2 vAcross;
varying float vAlpha;
varying float vRatio;

void main() {
  if (uKind == 1) {
    // White, with a dark rim that keeps it visible on the pale map.
    float away = length(vAcross);
    float rim = smoothstep(0.45, 0.95, away);
    gl_FragColor = vec4(mix(vec3(1.0), vec3(0.42, 0.53, 0.63), rim), vAlpha * (1.0 - smoothstep(0.85, 1.0, away)));
    return;
  }
  // The front of a streak is the strongest.
  float fade = 0.5 + 0.5 * vAcross.y;
  vec3 color = uKind == 0 ? vec3(0.07, 0.27, 0.55) : vec3(0.08, 0.13, 0.11);
  gl_FragColor = vec4(color, vAlpha * fade);
}
`

/** The part of the map that is on screen, in the terms the shader needs. */
export interface View {
  center: { x: number; y: number }
  zoom: number
  /** Heights where the weather ends and starts, in pixels. */
  heights: [low: number, high: number]
  size: [width: number, height: number]
}

export class Weather {
  readonly scene = new Scene()
  private readonly forecast: DataTexture
  private readonly reach: DataTexture
  private readonly shared
  private readonly meshes: Record<Kind, Mesh<InstancedBufferGeometry, ShaderMaterial>>

  constructor(
    private readonly grid: WeatherGrid,
    heatmap: Heatmap,
    legend: Legend,
  ) {
    const { west, south, cellDegrees, columns, rows, data } = grid
    this.forecast = new DataTexture(data, columns, rows, RGBAFormat, FloatType)
    this.forecast.minFilter = this.forecast.magFilter = NearestFilter

    // How strong the shading is at each place, which fades away from the routes.
    const strength = new Uint8Array(heatmap.width * heatmap.height)
    heatmap.pixels.forEach((pixel, i) => (strength[pixel] = 255 * (heatmap.strength[i] ?? 0)))
    this.reach = new DataTexture(strength, heatmap.width, heatmap.height, RedFormat)
    this.reach.minFilter = this.reach.magFilter = LinearFilter
    this.reach.needsUpdate = true
    const [northWest, , southEast] = heatmap.corners.map((c) => MercatorCoordinate.fromLngLat(c))

    this.shared = {
      uTime: { value: 0 },
      uShare: { value: 1 },
      uBox: { value: 1 },
      uBoxOffset: { value: new Vector2() },
      uBoxScale: { value: 1 },
      uCenter: { value: new Vector3() },
      uHeights: { value: new Vector2() },
      uViewport: { value: new Vector2() },
      uForecast: { value: this.forecast },
      uReach: { value: this.reach },
      uReachEdges: {
        value: new Vector4(northWest?.x, northWest?.y, southEast?.x, southEast?.y),
      },
      uGrid: { value: new Vector4(west, south, cellDegrees, 0) },
    }
    this.meshes = {
      rain: this.createMesh('rain', legend.rain_inches_per_hour.no_travel),
      snow: this.createMesh('snow', legend.snow_inches_per_hour.no_travel),
      wind: this.createMesh('wind', legend.wind_mph.no_travel),
    }
    this.scene.add(...Object.values(this.meshes))
  }

  /** Shows what is in the grid now, limited to these kinds. True if there is anything to move. */
  show(kinds: readonly Kind[]): boolean {
    this.forecast.needsUpdate = true
    const { data } = this.grid
    const has: Record<Kind, boolean> = { rain: false, snow: false, wind: false }
    for (let at = 0; at < data.length; at += 4) {
      has.rain ||= (data[at] ?? 0) > 0
      has.snow ||= (data[at + 1] ?? 0) > 0
      has.wind ||= data[at + 2] !== 0 || data[at + 3] !== 0
    }
    let hasAny = false
    for (const kind of KINDS) {
      this.meshes[kind].visible = has[kind] && kinds.includes(kind)
      hasAny ||= this.meshes[kind].visible
    }
    return hasAny
  }

  update(seconds: number, { center, zoom, heights, size }: View): void {
    const { uTime, uShare, uBox, uBoxOffset, uBoxScale, uCenter, uHeights, uViewport } = this.shared
    // Places are fixed on the ground at whole zoom levels, so weather stays where it is while the
    // map moves. The box of weather repeats around the centre of the map.
    const world = 512 * 2 ** Math.round(zoom)
    const box = Math.max(...size) * 1.7
    uTime.value = seconds
    uBox.value = box
    uShare.value = Math.min(1, box / FULL_BOX_PX)
    for (const kind of KINDS) {
      this.meshes[kind].geometry.instanceCount = Math.ceil(COUNTS[kind] * uShare.value)
    }
    uBoxOffset.value.set((center.x * world) % box, (center.y * world) % box)
    uBoxScale.value = 2 ** (zoom - Math.round(zoom))
    uCenter.value.set(center.x, center.y, world)
    uHeights.value.set(...heights)
    uViewport.value.set(...size)
  }

  dispose(): void {
    this.forecast.dispose()
    this.reach.dispose()
    for (const { geometry, material } of Object.values(this.meshes)) {
      geometry.dispose()
      material.dispose()
    }
  }

  private createMesh(kind: Kind, limit: number) {
    const count = COUNTS[kind]
    const geometry = new InstancedBufferGeometry()
    const corners = Float32Array.from([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0])
    geometry.setAttribute('position', new BufferAttribute(corners, 3))
    geometry.setIndex([0, 1, 2, 0, 2, 3])
    geometry.instanceCount = count
    const seeds = Float32Array.from({ length: count * 4 }, Math.random)
    geometry.setAttribute('seed', new InstancedBufferAttribute(seeds, 4))
    const ranks = Float32Array.from({ length: count }, (_, i) => i / count)
    geometry.setAttribute('rank', new InstancedBufferAttribute(ranks, 1))

    const material = new ShaderMaterial({
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: {
        ...this.shared,
        uKind: { value: KIND_NUMBER[kind] },
        uLimit: { value: limit },
      },
      transparent: true,
      // Mountains hide what is behind them, but drops do not hide each other.
      depthWrite: false,
      side: DoubleSide,
    })
    const mesh = new Mesh(geometry, material)
    mesh.frustumCulled = false
    return mesh
  }
}
