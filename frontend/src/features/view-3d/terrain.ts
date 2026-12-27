import { NavigationControl, type Map as MapLibreMap } from 'maplibre-gl'

/** How many times higher the ground is drawn. The interface says so beside the switch. */
export const HEIGHT_FACTOR = 5
const PITCH = 58
/** Close enough to see mountains, and far enough to see the weather around the truck. */
const NEAREST_ZOOM = 8.5
const TERRAIN = 'terrain'
const HILLS = 'hills'
const TILES = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'
const CREDITS = '<a href="https://registry.opendata.aws/terrain-tiles/">Terrain Tiles</a>'

/** Raises the ground and lets the camera tilt and turn. Returns what undoes it. */
export function addTerrain(map: MapLibreMap): () => void {
  // The map draws sharper shadows when they do not share a source with the ground.
  for (const id of [TERRAIN, HILLS]) {
    map.addSource(id, {
      type: 'raster-dem',
      tiles: [TILES],
      encoding: 'terrarium',
      tileSize: 256,
      maxzoom: 12,
      attribution: CREDITS,
    })
  }
  // Under the weather and the routes.
  const above = map.getLayer('heatmap') ? 'heatmap' : 'other-routes-edge'
  map.addLayer(
    {
      id: HILLS,
      type: 'hillshade',
      source: HILLS,
      paint: { 'hillshade-exaggeration': 0.6, 'hillshade-shadow-color': '#3d4a45' },
    },
    above,
  )
  map.setTerrain({ source: TERRAIN, exaggeration: HEIGHT_FACTOR })
  const compass = new NavigationControl({ showZoom: false, visualizePitch: true })
  map.addControl(compass, 'top-right')
  allowTurning(map, true)

  return () => {
    allowTurning(map, false)
    map.removeControl(compass)
    map.setTerrain(null)
    map.removeLayer(HILLS).removeSource(HILLS).removeSource(TERRAIN)
  }
}

export function allowTurning(map: MapLibreMap, isAllowed: boolean) {
  if (isAllowed) {
    map.dragRotate.enable()
    map.touchPitch.enable()
    map.touchZoomRotate.enableRotation()
    map.keyboard.enableRotation()
  } else {
    map.dragRotate.disable()
    map.touchPitch.disable()
    map.touchZoomRotate.disableRotation()
    map.keyboard.disableRotation()
  }
}

export function lookAt(map: MapLibreMap, center: [number, number]) {
  map.easeTo({ center, zoom: Math.max(map.getZoom(), NEAREST_ZOOM), pitch: PITCH, duration: 1200 })
}

/** Moves the camera only when the place would be near the edge of the map or outside it. */
export function keepInView(map: MapLibreMap, place: [number, number]) {
  const { x, y } = map.project(place)
  const { clientWidth, clientHeight } = map.getContainer()
  const { top = 0, bottom = 0 } = map.getPadding()
  const height = clientHeight - top - bottom
  const isInside =
    x > clientWidth * 0.15 &&
    x < clientWidth * 0.85 &&
    y > top + height * 0.2 &&
    y < top + height * 0.85
  if (!isInside) map.easeTo({ center: place, duration: 700 })
}
