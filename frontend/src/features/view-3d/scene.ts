import {
  MercatorCoordinate,
  type CustomLayerInterface,
  type CustomRenderMethodInput,
  type Map as MapLibreMap,
} from 'maplibre-gl'
import { Camera, Matrix4, WebGLRenderer, type Mesh, type Object3D } from 'three'

import type { Plan, Route } from '../../api/types'
import type { Heatmap, Layer } from '../forecast-slider/heatmap'
import { truckAt } from '../trip-map/geometry'
import { FrameWatch } from './frameWatch'
import { createTruck } from './truck'
import { Weather, type Kind } from './weather'
import { createWeatherGrid, fillWeatherGrid } from './weatherGrid'

const LAYER = 'weather-and-truck'
const KINDS: Record<Layer, readonly Kind[]> = {
  risk: ['rain', 'snow', 'wind'],
  wind: ['wind'],
  rain: ['rain'],
  snow: ['snow'],
}
const TILE_PX = 512
/** How far above the ground the weather starts. */
const WEATHER_PX = 130
/** The ground is measured at this many places across and down the view. */
const SAMPLES = 5
const SAMPLE_EVERY_MS = 400
/** How quickly the truck and the weather follow a change. Higher is quicker. */
const FOLLOW_RATE = 6
const CLOSE_ENOUGH_MS = 1000

export interface Shown {
  route: Route
  hour: number
  layer: Layer | null
}

interface Options {
  /** Without motion the truck jumps, and the weather is a still picture. */
  hasMotion: boolean
  onTooSlow: () => void
}

/** Draws the truck and the weather of one plan inside the map's own 3D scene. */
export class TripScene implements CustomLayerInterface {
  readonly id = LAYER
  readonly type = 'custom'
  readonly renderingMode = '3d'

  private renderer: WebGLRenderer | null = null
  private readonly camera = new Camera()
  private readonly grid
  private readonly weather: Weather
  private readonly truck = createTruck()
  private readonly watch = new FrameWatch()

  private shown: Shown | null = null
  private hasWeather = false
  private truckTime = 0
  private ground = { low: 0, high: 0, isMeasured: false }
  private measuredAt = -Infinity
  private lastFrame: number | null = null
  private seconds = 0

  constructor(
    private readonly map: MapLibreMap,
    private readonly plan: Plan,
    heatmap: Heatmap,
    private readonly options: Options,
  ) {
    this.grid = createWeatherGrid(plan)
    this.weather = new Weather(this.grid, heatmap, plan.legend)
  }

  show(shown: Shown): void {
    const moment = Date.parse(this.plan.heatmap.hours[shown.hour] ?? '')
    if (shown.route !== this.shown?.route || !this.options.hasMotion) this.truckTime = moment
    this.shown = shown
    fillWeatherGrid(this.grid, this.plan, shown.hour)
    this.hasWeather = this.weather.show(shown.layer ? KINDS[shown.layer] : [])
    this.map.triggerRepaint()
  }

  onAdd(map: MapLibreMap, gl: WebGL2RenderingContext): void {
    this.renderer = new WebGLRenderer({ canvas: map.getCanvas(), context: gl })
    this.renderer.autoClear = false
    document.addEventListener('visibilitychange', this.rest)
  }

  onRemove(): void {
    document.removeEventListener('visibilitychange', this.rest)
    this.weather.dispose()
    disposeAll(this.truck.scene)
    this.renderer?.dispose()
    this.renderer = null
  }

  render(gl: WebGL2RenderingContext, { defaultProjectionData }: CustomRenderMethodInput): void {
    const { map, renderer, shown, camera } = this
    if (!renderer || !shown) return
    const now = performance.now()
    const passed = this.lastFrame === null ? 0 : Math.min(100, now - this.lastFrame) / 1000

    const zoom = map.getZoom()
    const center = MercatorCoordinate.fromLngLat(map.getCenter())
    const world = TILE_PX * 2 ** zoom
    const pixelsPerMeter = center.meterInMercatorCoordinateUnits() * world
    const { clientWidth, clientHeight } = map.getContainer()

    // Places near the middle of the map get small numbers, which the graphics card needs to be exact.
    camera.projectionMatrix
      .fromArray(defaultProjectionData.mainMatrix)
      .multiply(new Matrix4().makeTranslation(center.x, center.y, 0))
      .multiply(new Matrix4().makeScale(1 / world, -1 / world, 1 / world))
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()

    const follow = this.options.hasMotion ? 1 - Math.exp(-FOLLOW_RATE * passed) : 1
    this.measureGround(now, follow)
    if (this.options.hasMotion) this.seconds += passed
    this.weather.update(this.seconds, {
      center,
      zoom,
      heights: [this.ground.low * pixelsPerMeter, this.ground.high * pixelsPerMeter + WEATHER_PX],
      size: [clientWidth, clientHeight],
    })

    const target = Date.parse(this.plan.heatmap.hours[shown.hour] ?? '')
    const isDriving = Math.abs(target - this.truckTime) > CLOSE_ENOUGH_MS
    this.truckTime = isDriving ? this.truckTime + (target - this.truckTime) * follow : target
    const { position, heading } = truckAt(shown.route, this.truckTime)
    const place = MercatorCoordinate.fromLngLat(position)
    this.truck.truck.position.set(
      (place.x - center.x) * world,
      (center.y - place.y) * world,
      (map.queryTerrainElevation(position) ?? 0) * pixelsPerMeter,
    )
    this.truck.truck.rotation.z = (-heading * Math.PI) / 180

    renderer.resetState()
    renderer.setViewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight)
    if (this.hasWeather) renderer.render(this.weather.scene, camera)
    // The truck is drawn far larger than life, so a hill would cut through it.
    renderer.clearDepth()
    renderer.render(this.truck.scene, camera)

    const isMoving = this.options.hasMotion && (this.hasWeather || isDriving)
    if (isMoving) {
      this.lastFrame = now
      map.triggerRepaint()
      if (this.watch.frame(now)) this.options.onTooSlow()
    } else this.rest()
  }

  private readonly rest = () => {
    this.lastFrame = null
    this.watch.pause()
  }

  /** Finds the lowest and highest ground in view, so that weather falls onto it from above. */
  private measureGround(now: number, follow: number): void {
    const { map } = this
    if (now - this.measuredAt > SAMPLE_EVERY_MS) {
      this.measuredAt = now
      const { clientWidth, clientHeight } = map.getContainer()
      const heights: number[] = []
      for (let i = 0; i < SAMPLES * SAMPLES; i++) {
        const x = ((i % SAMPLES) + 0.5) / SAMPLES
        const y = (Math.floor(i / SAMPLES) + 0.5) / SAMPLES
        const place = map.unproject([x * clientWidth, y * clientHeight])
        heights.push(map.queryTerrainElevation(place) ?? 0)
      }
      this.groundTarget = { low: Math.min(...heights), high: Math.max(...heights) }
    }
    const { ground, groundTarget } = this
    const part = ground.isMeasured ? follow : 1
    ground.low += (groundTarget.low - ground.low) * part
    ground.high += (groundTarget.high - ground.high) * part
    ground.isMeasured = true
  }

  private groundTarget = { low: 0, high: 0 }
}

function disposeAll(root: Object3D): void {
  root.traverse((object) => {
    const { geometry, material } = object as Partial<Mesh>
    geometry?.dispose()
    for (const one of [material ?? []].flat()) one.dispose()
  })
}
