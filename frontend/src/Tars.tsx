import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import { CanvasTexture, EquirectangularReflectionMapping, MeshStandardMaterial, SRGBColorSpace, type Group, type Mesh } from 'three'
import { sfx } from './sound'

const still = matchMedia('(prefers-reduced-motion: reduce)').matches
const W = 0.35, H = 2.2, D = 0.36, GAP = 0.025   // one slab
const HINGE = H * 0.22                           // the axle the slabs turn on, measured up from the centre
const FLOOR = -H / 2
const STEPS = 4, WALK_S = 2.4, START_X = 4.4     // the walk in from the right
const GESTURE_S = 1.7
export const LEAVE_S = 1.5                        // how long he takes to roll away
const smooth = (p: number) => { const c = Math.min(1, Math.max(0, p)); return c * c * (3 - 2 * c) }
const hold = (g: number) => smooth(g / 0.25) * (1 - smooth((g - 0.7) / 0.3))   // up, hold, down

/** The plating of one slab: brushed steel in three blocks, with panel lines, rivets, vents and markings. */
function skin(i: number) {
  const c = document.createElement('canvas'); c.width = 160; c.height = 1000
  const g = c.getContext('2d')!
  let seed = 11 + i * 37
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  g.fillStyle = '#9ba2a9'; g.fillRect(0, 0, 160, 1000)
  for (let y = 0; y < 1000; y++) {   // brushed across the grain
    g.fillStyle = rnd() < 0.5 ? `rgba(255,255,255,${rnd() * 0.12})` : `rgba(0,0,0,${rnd() * 0.14})`
    g.fillRect(0, y, 160, 1)
  }
  // a groove with a lit lower lip, so it reads as cut into the metal
  const groove = (x: number, y: number, w: number, h: number) => {
    g.fillStyle = '#000b'; g.fillRect(x, y, w, h)
    g.fillStyle = '#fff6'; g.fillRect(x + (h > w ? w : 0), y + (h > w ? 0 : h), h > w ? 1 : w, h > w ? h : 1)
  }
  const frame = (x: number, y: number, w: number, h: number) => { groove(x, y, w, 2); groove(x, y + h, w, 2); groove(x, y, 2, h); groove(x + w, y, 2, h) }
  const rivet = (x: number, y: number) => { g.fillStyle = '#0009'; g.beginPath(); g.arc(x, y, 2.6, 0, 7); g.fill(); g.fillStyle = '#fff8'; g.beginPath(); g.arc(x - 0.8, y - 0.8, 1, 0, 7); g.fill() }
  for (let b = 0; b < 3; b++) {
    const top = b * 1000 / 3
    frame(9, top + 12, 142, 309)
    for (const [x, y] of [[18, 22], [142, 22], [18, 311], [142, 311]]) rivet(x, top + y)
    if (b === 0 && i !== 1) {
      if (i === 2) {   // the nameplate
        g.fillStyle = '#1d2024'; g.font = 'bold 22px ui-monospace, Menlo, monospace'; g.fillText('TARS', 24, top + 62)
        for (let r = 0; r < 4; r++) { g.fillStyle = '#0007'; g.fillRect(24, top + 76 + r * 9, 40 + rnd() * 70, 3) }
      }
      // rows of raised dots, like the markings on the upper blocks
      for (let r = 0; r < 14; r++) for (let col = 0; col < 8; col++) if (rnd() < 0.55) rivet(28 + col * 15, top + (i === 2 ? 180 : 60) + r * 9 * (i === 2 ? 1 : 1.9))
    }
    if (b === 1) {   // one access panel per slab, each in its own place
      frame(i % 2 ? 84 : 24, top + 50 + rnd() * 90, 52, 120)
      if (i === 0 || i === 3) for (let r = 0; r < 5; r++) groove(i ? 30 : 94, top + 262 + r * 9, 36, 3)
    }
    if (b === 2) {   // vents on the legs, a service plate on the inner pair
      if (i === 0 || i === 3) for (let r = 0; r < 9; r++) groove(30, top + 60 + r * 13, 100, 4)
      else { frame(46, top + 170, 68, 80); for (const [x, y] of [[54, 178], [106, 178], [54, 242], [106, 242]]) rivet(x, top + y) }
    }
  }
  const map = new CanvasTexture(c)
  map.colorSpace = SRGBColorSpace; map.anisotropy = 8
  return map
}

/** What the steel reflects: a dark room with a bright ceiling and two strip lights. */
function room() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 128
  const g = c.getContext('2d')!, sky = g.createLinearGradient(0, 0, 0, 128)
  sky.addColorStop(0, '#f2f6fb'); sky.addColorStop(0.42, '#59616b'); sky.addColorStop(0.58, '#1c2026'); sky.addColorStop(1, '#050607')
  g.fillStyle = sky; g.fillRect(0, 0, 256, 128)
  g.fillStyle = '#ffffff'; g.fillRect(40, 30, 14, 50); g.fillRect(170, 22, 22, 44)
  const map = new CanvasTexture(c)
  map.mapping = EquirectangularReflectionMapping; map.colorSpace = SRGBColorSpace
  return map
}

function Robot({ line, accent, leaving }: { line: string; accent: string; leaving: boolean }) {
  const body = useRef<Group>(null)
  const shadow = useRef<Mesh>(null)
  const slabs = useRef<(Group | null)[]>([])
  const display = useRef<Group>(null)
  const s = useRef({ t: still ? WALK_S + 2 : 0, line: '', gestureAt: -9, kind: -1, talkUntil: 0, step: 0, leaveAt: -1 }).current
  const plating = useMemo(() => {   // per slab: plated on the four tall faces, plain steel on the two ends
    const end = new MeshStandardMaterial({ color: '#7d848b', metalness: 0.9, roughness: 0.42 })
    return [0, 1, 2, 3].map(i => {
      const side = new MeshStandardMaterial({ map: skin(i), metalness: 0.9, roughness: 0.42 })
      return [side, side, end, end, side, side]
    })
  }, [])
  const scene = useThree(three => three.scene)
  useEffect(() => {
    scene.environment = room()
    scene.environmentIntensity = 0.65
    return () => { scene.environment = null }
  }, [scene])
  const blob = useMemo(() => {   // a soft round shadow, so he stands on something
    const c = document.createElement('canvas'); c.width = c.height = 128
    const g = c.getContext('2d')!, fill = g.createRadialGradient(64, 64, 4, 64, 64, 64)
    fill.addColorStop(0, '#000c'); fill.addColorStop(1, '#0000')
    g.fillStyle = fill; g.fillRect(0, 0, 128, 128)
    return new CanvasTexture(c)
  }, [])

  useFrame(({ pointer }, dt) => {
    s.t += Math.min(dt, 0.1)
    if (s.line !== line) {   // a new line: one gesture, and the display talks for as long as it types
      s.line = line
      s.gestureAt = Math.max(s.t, WALK_S + 0.5)
      s.kind = (s.kind + 1) % 3
      s.talkUntil = s.gestureAt + line.length * 0.032 + 0.6
    }

    // The walk: outer and inner pair swing against each other, and he moves one stride per swing.
    const k = Math.min(1, s.t / WALK_S) * STEPS
    const stride = Math.floor(k)
    if (stride > s.step && stride <= STEPS) { s.step = stride; sfx.step() }
    const swing = Math.sin(Math.PI * k) * 0.4
    const lift = Math.abs(Math.sin(Math.PI * k)) * 0.09
    // Leaving: he turns away, the slabs spread into four spokes, and he rolls off as a wheel.
    if (leaving && s.leaveAt < 0) s.leaveAt = s.t
    const gone = s.leaveAt < 0 ? -1 : s.t - s.leaveAt
    const turn = smooth(gone / 0.4), spread = smooth(gone / 0.5)
    const roll = Math.max(0, gone - 0.3) ** 2 * 3.2
    const x = START_X * (1 - (Math.min(stride, STEPS - 1) + smooth(k - Math.min(stride, STEPS - 1))) / STEPS)
      + roll * (H / 2 + HINGE)   // as far as a wheel of that radius rolls without slipping

    const after = s.t - WALK_S                                    // seconds since he arrived
    const settle = after > 0 ? Math.exp(-5 * after) * Math.cos(11 * after) : 0
    const g = (s.t - s.gestureAt) / GESTURE_S
    const act = g > 0 && g < 1 && !still ? hold(g) : 0
    const talking = s.t > s.gestureAt && s.t < s.talkUntil && !still
    const idle = still ? 0 : 1

    if (body.current) {
      body.current.position.set(x, lift + idle * Math.sin(s.t * 1.3) * 0.012 + (talking ? Math.sin(s.t * 17) * 0.004 : 0), 0)
      // side-on while walking, then he turns to face the reader and follows the pointer a little
      body.current.rotation.y = turn * 1.25 + (1 - turn) * (-1.15 + smooth(after / 0.8) * 0.8 + idle * (Math.sin(s.t * 0.55) * 0.04 + pointer.x * 0.22) - (s.kind === 0 ? act * 0.12 : 0))
      body.current.rotation.x = (1 - turn) * (-0.09 * settle - idle * pointer.y * 0.06 + (s.kind === 2 ? act * 0.13 * Math.sin(g * Math.PI * 4) : 0))
    }
    if (shadow.current) {
      shadow.current.position.x = x
      shadow.current.scale.setScalar(1 - lift * 2.5)
    }
    const shuffle = after > 2 && !still ? Math.sin(Math.PI * Math.min(1, (after % 7) / 0.9)) * 0.1 : 0   // shifts his weight now and then
    slabs.current.forEach((slab, i) => {
      if (!slab) return
      const outer = i === 0 || i === 3
      slab.rotation.x = (1 - spread) * (swing * (outer ? 1 : -0.8)
        + (s.kind === 0 && i === 3 ? -act * 1.05 : 0)        // points with one arm
        + (s.kind === 1 ? act * (i - 1.5) * 0.5 : 0)         // fans out like spokes
        + (i === 0 ? shuffle : 0))
        + spread * i * Math.PI / 2 + roll
    })
    display.current?.children.forEach((row, i) => {
      row.scale.x = talking ? 0.3 + 0.7 * Math.abs(Math.sin(s.t * (6 + i * 2.7) + i * 1.9)) : [0.9, 0.6, 0.8, 0.45, 0.7][i]
    })
  })

  return (
    <>
      <mesh ref={shadow} position={[START_X, FLOOR + 0.001, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[3.4, 2]} />
        <meshBasicMaterial map={blob} transparent depthWrite={false} />
      </mesh>
      <group ref={body} position={[START_X, 0, 0]}>
        {/* the axle through all four slabs, with a cap on each side */}
        <mesh position={[0, HINGE, 0]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.05, 0.05, 4 * W + 3 * GAP + 0.06, 20]} />
          <meshStandardMaterial color="#15171a" metalness={0.6} roughness={0.5} />
        </mesh>
        {[0, 1, 2, 3].map(i => (
          <group key={i} ref={el => { slabs.current[i] = el }} position={[(i - 1.5) * (W + GAP), HINGE, 0]}>
            <mesh position={[0, -HINGE, 0]} material={plating[i]}>
              <boxGeometry args={[W, H, D]} />
            </mesh>
            {/* the seams that divide each slab into blocks */}
            {[H / 6, -H / 6].map(y => (
              <mesh key={y} position={[0, y - HINGE, 0]}>
                <boxGeometry args={[W + 0.004, 0.02, D + 0.004]} />
                <meshBasicMaterial color="#08090b" />
              </mesh>
            ))}
            {i === 1 && (
              <group position={[0, 0.74 - HINGE, D / 2 + 0.003]}>
                <mesh position={[0, 0, -0.001]}><planeGeometry args={[W * 0.9, 0.46]} /><meshBasicMaterial color="#23272c" /></mesh>
                <mesh><planeGeometry args={[W * 0.82, 0.4]} /><meshBasicMaterial color="#030405" /></mesh>
                <group ref={display} position={[-W * 0.34, 0.12, 0.002]}>
                  {[0, 1, 2, 3, 4].map(n => (
                    // each row grows from its left edge, like text being written
                    <group key={n} position={[0, -n * 0.06, 0]}>
                      <mesh position={[W * 0.34, 0, 0]}><planeGeometry args={[W * 0.68, 0.02]} /><meshBasicMaterial color={accent} /></mesh>
                    </group>
                  ))}
                </group>
              </group>
            )}
            {i === 2 && [0, 1, 2].map(n => (
              <mesh key={n} position={[(n - 1) * 0.07, 0.825 - HINGE, D / 2 + 0.003]}>
                <circleGeometry args={[0.018, 12]} />
                <meshBasicMaterial color={n === 0 ? accent : '#2a2e33'} />
              </mesh>
            ))}
          </group>
        ))}
      </group>
    </>
  )
}

/** TARS. He walks in from the right, gestures and talks whenever `line` changes, and rolls away when `leaving`. */
export function Tars({ line, accent, leaving = false }: { line: string; accent: string; leaving?: boolean }) {
  return (
    <Canvas dpr={[1, 2]} camera={{ position: [0, 0.35, 6.6], fov: 32 }} aria-hidden>
      <hemisphereLight args={['#dfe8ff', '#20242c', 0.5]} />
      <directionalLight position={[-3, 4, 6]} intensity={1.6} />
      <pointLight position={[3.5, 1.5, -2.5]} color={accent} intensity={45} />
      <pointLight position={[0, FLOOR + 0.3, 2]} color={accent} intensity={2} />
      <Robot line={line} accent={accent} leaving={leaving} />
    </Canvas>
  )
}
