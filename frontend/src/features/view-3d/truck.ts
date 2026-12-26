import {
  AmbientLight,
  BoxGeometry,
  CylinderGeometry,
  DirectionalLight,
  Group,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  RingGeometry,
  Scene,
} from 'three'

/** On screen, whatever the zoom. A truck at its real size would be too small to see. */
const LENGTH_PX = 78
const LENGTH = 16

/** A tractor and trailer that faces north, standing on the ground, in a scene with its own light. */
export function createTruck(): { scene: Scene; truck: Group } {
  const truck = new Group()
  const white = new MeshLambertMaterial({ color: '#ffffff' })
  const green = new MeshLambertMaterial({ color: '#0b7a4e' })
  const dark = new MeshLambertMaterial({ color: '#14211c' })
  const glass = new MeshLambertMaterial({ color: '#7fa6b8' })

  const box = (
    size: [number, number, number],
    at: [number, number, number],
    material: Mesh['material'],
  ) => {
    const mesh = new Mesh(new BoxGeometry(...size), material)
    mesh.position.set(...at)
    truck.add(mesh)
  }
  // East, north and up.
  box([2.9, 10.4, 3.2], [0, -2.6, 2.9], white)
  box([2.96, 10.44, 0.5], [0, -2.6, 2.2], green)
  box([2.4, 15, 0.5], [0, -0.4, 1.05], dark)
  box([2.7, 2.6, 2.9], [0, 4.3, 2.7], green)
  box([2.5, 1.9, 1.5], [0, 6.4, 1.95], green)
  box([2.4, 0.2, 1], [0, 5.62, 3.4], glass)

  const wheel = new CylinderGeometry(0.75, 0.75, 3.1, 14).rotateZ(Math.PI / 2)
  for (const north of [-6.8, -5.1, 2.6, 4.2, 6.5]) {
    const mesh = new Mesh(wheel, dark)
    mesh.position.set(0, north, 0.75)
    truck.add(mesh)
  }

  // Keeps the truck easy to find on shading of any colour.
  const disc = new Mesh(
    new RingGeometry(0, 9, 48),
    new MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.55 }),
  )
  const edge = new Mesh(new RingGeometry(9, 9.5, 48), new MeshBasicMaterial({ color: '#14211c' }))
  disc.position.z = edge.position.z = 0.05
  truck.add(disc, edge)
  truck.scale.setScalar(LENGTH_PX / LENGTH)

  const sun = new DirectionalLight('#ffffff', 2.4)
  sun.position.set(-1, -1.4, 2)
  const scene = new Scene().add(truck, sun, new AmbientLight('#ffffff', 1.5))
  // The map's own matrix is used, so the library cannot tell what is outside the view.
  scene.traverse((object) => (object.frustumCulled = false))
  return { scene, truck }
}
