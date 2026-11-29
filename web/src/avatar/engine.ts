// 3D patient renderer: three.js + three-vrm (VRM 1.0 models) + HeadAudio (lip shapes from audio).
// Avatar.tsx owns one instance per mounted avatar. The patient's voice is only *listened to*
// (HeadAudio has no output): P1 keeps playing it, nothing here can delay it or play it twice.

import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { VRMLoaderPlugin, VRMUtils, type VRM } from '@pixiv/three-vrm'
import { HeadAudio } from '@met4citizen/headaudio/modules/headaudio.mjs'
import workletUrl from '@met4citizen/headaudio/dist/headworklet.min.mjs?url'
import modelUrl from '@met4citizen/headaudio/dist/model-en-mixed.bin?url'
import { modelBytes, type ModelSlot } from './models'
import type { AvatarMood } from './moods'

// ---- Tuning (kept subtle on purpose: a patient, not a cartoon) ---------------------------------

const FPS_CAP = 30
// Sharpness: start at the screen's own density (max 2) and step down automatically if the laptop
// can't hold ~30 fps, so the face never lags. Steps back up when there is headroom.
const MAX_PIXEL_RATIO = 2
const MIN_PIXEL_RATIO = 1 // below 1, hair and lash edges turn blocky

// Patient faces, built from FACS action units (Ekman & Friesen) mapped to ARKit shapes:
//   AU1 inner brow raise → browInnerUp   AU2 outer brow raise → browOuterUp*   AU4 brow lowerer → browDown*
//   AU5 upper lid raise → eyeWide*       AU6 cheek raise → cheekSquint*        AU7 lid tightener → eyeSquint*
//   AU12 lip corner pull → mouthSmile*   AU15 lip corner depress → mouthFrown*  AU24 lip press → mouthPress*
// Happiness = 6+12, sadness = 1+4+15, fear = 1+2+4+5(+20). Values are the face at intensity 1 ("very");
// the engine scales them by the mood's intensity, so a mild worry is a hint and a strong one is clear.
// Kept below the model's maximum on purpose: noticeable, never theatrical.
const MOOD_ARKIT: Record<AvatarMood, Record<string, number>> = {
  neutral: {},
  // AU1+AU4 (the knitted "worry" brow) + a little AU15/AU24.
  worried: { browInnerUp: 0.85, browDownLeft: 0.2, browDownRight: 0.2, mouthFrownLeft: 0.3, mouthFrownRight: 0.3, mouthPressLeft: 0.25, mouthPressRight: 0.25 },
  // Anxious = tense, not startled: knitted brows (AU1+4), slightly tightened lids (AU7), pressed lips
  // (AU24); the restlessness (darting glances, more blinks) does the rest. No wide eyes.
  anxious: { browInnerUp: 0.75, browDownLeft: 0.35, browDownRight: 0.35, eyeSquintLeft: 0.2, eyeSquintRight: 0.2, mouthPressLeft: 0.55, mouthPressRight: 0.55, mouthFrownLeft: 0.15, mouthFrownRight: 0.15 },
  // Astonished (the old "anxious" face, which read as surprise): raised brows (AU1+2), wide eyes (AU5),
  // slightly dropped jaw (AU26). For shock at bad news.
  astonished: { browInnerUp: 0.9, browOuterUpLeft: 0.55, browOuterUpRight: 0.55, eyeWideLeft: 0.5, eyeWideRight: 0.5, jawOpen: 0.05 },
  // AU1+4+15.
  sad: { browInnerUp: 0.9, browDownLeft: 0.25, browDownRight: 0.25, mouthFrownLeft: 0.75, mouthFrownRight: 0.75, eyeSquintLeft: 0.15, eyeSquintRight: 0.15 },
  // AU6+12, warm not wide: a moderate smile with soft cheeks and relaxed brows. Strong lid squint,
  // brow lowering or a full-width smile read as a smirk ("evil"), so they're left out.
  happy: { mouthSmileLeft: 0.5, mouthSmileRight: 0.5, cheekSquintLeft: 0.35, cheekSquintRight: 0.35, eyeSquintLeft: 0.08, eyeSquintRight: 0.08, browInnerUp: 0.12 },
  relieved: { mouthSmileLeft: 0.3, mouthSmileRight: 0.3, cheekSquintLeft: 0.15, cheekSquintRight: 0.15, browInnerUp: 0.25 },
  uncomfortable: { browInnerUp: 0.45, browDownLeft: 0.15, browDownRight: 0.15, mouthPressLeft: 0.55, mouthPressRight: 0.55, eyeSquintLeft: 0.2, eyeSquintRight: 0.2 },
  // Small, tight smile + looking away (see behaviour).
  embarrassed: { mouthSmileLeft: 0.2, mouthSmileRight: 0.12, mouthPressLeft: 0.35, mouthPressRight: 0.35, browInnerUp: 0.35 },
  // AU4+6+7 + pressed lips.
  pain: { browDownLeft: 0.7, browDownRight: 0.7, browInnerUp: 0.45, eyeSquintLeft: 0.75, eyeSquintRight: 0.75, cheekSquintLeft: 0.3, cheekSquintRight: 0.3, mouthPressLeft: 0.5, mouthPressRight: 0.5 },
  // Heavy lids (half-closed), slack face.
  tired: { eyeBlinkLeft: 0.25, eyeBlinkRight: 0.25, browInnerUp: 0.2, mouthFrownLeft: 0.15, mouthFrownRight: 0.15 },
  frustrated: { browDownLeft: 0.75, browDownRight: 0.75, mouthPressLeft: 0.65, mouthPressRight: 0.65, mouthFrownLeft: 0.2, mouthFrownRight: 0.2 },
  confused: { browInnerUp: 0.45, browDownLeft: 0.6, browOuterUpRight: 0.65, mouthPressLeft: 0.25 },
  // Looking up/aside while recalling, slight lip press.
  thinking: { browDownLeft: 0.3, browInnerUp: 0.2, mouthPressLeft: 0.3, mouthPressRight: 0.2 },
}
type Emotion = 'happy' | 'angry' | 'sad' | 'relaxed' | 'surprised'
const MOOD_MIX: Record<AvatarMood, Partial<Record<Emotion, number>>> = {
  neutral: {},
  worried: { sad: 0.4, surprised: 0.15 },
  anxious: { sad: 0.35, angry: 0.1 },
  astonished: { surprised: 0.55 },
  sad: { sad: 0.7 },
  happy: { happy: 0.6 },
  uncomfortable: { sad: 0.3, angry: 0.15 },
  pain: { sad: 0.4, angry: 0.35 },
  frustrated: { angry: 0.5 },
  confused: { surprised: 0.25, sad: 0.15 },
  relieved: { relaxed: 0.5, happy: 0.15 },
  embarrassed: { happy: 0.15, sad: 0.2 },
  tired: { relaxed: 0.4, sad: 0.15 },
  thinking: { sad: 0.1 },
}
const EMOTIONS: Emotion[] = ['happy', 'angry', 'sad', 'relaxed', 'surprised']
// Behaviour per mood: where the eyes rest (down = negative) and how restless the patient is.
const MOOD_BEHAVIOUR: Partial<Record<AvatarMood, { gazeX?: number; gazeY: number; restless: number }>> = {
  anxious: { gazeY: -0.03, restless: 2 },
  astonished: { gazeY: 0, restless: 0.4 },
  worried: { gazeY: -0.05, restless: 1.3 },
  sad: { gazeY: -0.2, restless: 0.6 },
  uncomfortable: { gazeY: -0.12, restless: 1.4 },
  embarrassed: { gazeX: 0.25, gazeY: -0.2, restless: 1.3 },
  pain: { gazeY: -0.08, restless: 1.2 },
  tired: { gazeY: -0.12, restless: 0.5 },
  thinking: { gazeX: -0.3, gazeY: 0.18, restless: 0.7 },
}

// HeadAudio's 15 Oculus visemes → VRM's 5 mouth shapes (aa, ih, ou, ee, oh). Consonants only open a little.
type Mouth = 'aa' | 'ih' | 'ou' | 'ee' | 'oh'
const MOUTHS: Mouth[] = ['aa', 'ih', 'ou', 'ee', 'oh']
const VISEME_TO_MOUTH: Record<string, Partial<Record<Mouth, number>>> = {
  viseme_aa: { aa: 1 },
  viseme_E: { ee: 0.9 },
  viseme_I: { ih: 0.9 },
  viseme_O: { oh: 1 },
  viseme_U: { ou: 1 },
  viseme_SS: { ih: 0.35 },
  viseme_TH: { ih: 0.3, aa: 0.1 },
  viseme_DD: { ih: 0.3, aa: 0.15 },
  viseme_kk: { aa: 0.25, ih: 0.15 },
  viseme_nn: { ih: 0.25 },
  viseme_RR: { ou: 0.3, ih: 0.1 },
  viseme_CH: { ih: 0.3, ou: 0.2 },
  viseme_FF: { ih: 0.15 },
  viseme_PP: {},
  viseme_sil: {},
}
const MOUTH_GAIN = 0.42 // overall mouth opening; higher showed too much of the (stylised) teeth

export class AvatarEngine {
  /** Called when HeadAudio hears the patient start or stop talking (stream mode only). */
  onSpeaking: ((speaking: boolean) => void) | null = null

  private renderer: THREE.WebGLRenderer
  readonly scene = new THREE.Scene()
  readonly camera = new THREE.PerspectiveCamera(26, 1, 0.05, 20)
  private gazeTarget = new THREE.Object3D()
  private vrm: VRM
  private clock = new THREE.Timer()
  private raf = 0
  private running = false
  private sinceFrame = 0
  // Adaptive resolution
  private pixelRatio = 1
  private framesInWindow = 0
  private windowStart = 0
  private resize: ResizeObserver
  private node: HTMLElement
  private disposed = false

  // Animation state
  private mood: AvatarMood = 'neutral'
  private intensity = 0.6
  private arkitVel: Record<string, number> = {}
  private moodTarget: Partial<Record<Emotion, number>> = {}
  private moodNow: Record<Emotion, number> = { happy: 0, angry: 0, sad: 0, relaxed: 0, surprised: 0 }
  private faceMeshes: THREE.Mesh[] = []
  private arkitNow: Record<string, number> = {}
  private arkitApplied = new Map<THREE.Mesh, Map<number, number>>() // what we added last frame
  private hasArkit = false
  private visemes: Record<string, number> = {}
  private mouthNow: Record<Mouth, number> = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 }
  private level = 0
  private t = 0
  private nextBlink = 2
  private blinkT = -1
  private gazeOffset = new THREE.Vector3()
  private nextGlance = 3
  private bones: Partial<Record<'head' | 'neck' | 'chest' | 'spine', THREE.Object3D>> = {}

  // Audio
  private audioCtx: AudioContext | null = null
  private headaudio: HeadAudio | null = null
  private headaudioReady: Promise<HeadAudio> | null = null
  private attachSeq = 0
  private source: MediaStreamAudioSourceNode | null = null
  private keepAlive: HTMLAudioElement | null = null
  private streamDriven = false
  private lastEnded = 0

  private constructor(node: HTMLElement, vrm: VRM, renderer: THREE.WebGLRenderer) {
    this.node = node
    this.vrm = vrm
    this.renderer = renderer
    this.scene.add(vrm.scene)
    // Soft room light for natural skin, plus a warm key light from the front-left (like an exam room).
    const pmrem = new THREE.PMREMGenerator(renderer)
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture
    this.scene.environmentIntensity = 0.45
    pmrem.dispose()
    const key = new THREE.DirectionalLight(0xfff4e8, 1.4)
    key.position.set(0.7, 1.7, 1.5)
    this.scene.add(key)
    const fill = new THREE.DirectionalLight(0xe8f0ff, 0.45)
    fill.position.set(-1, 1.2, 1)
    this.scene.add(fill)
    this.scene.add(this.camera)
    this.scene.add(this.gazeTarget)
    if (vrm.lookAt) vrm.lookAt.target = this.gazeTarget

    const h = vrm.humanoid
    this.bones = {
      head: h.getNormalizedBoneNode('head') ?? undefined,
      neck: h.getNormalizedBoneNode('neck') ?? undefined,
      chest: h.getNormalizedBoneNode('chest') ?? h.getNormalizedBoneNode('upperChest') ?? undefined,
      spine: h.getNormalizedBoneNode('spine') ?? undefined,
    }
    vrm.scene.traverse((o) => {
      const m = o as THREE.Mesh
      if (m.isMesh && m.morphTargetDictionary && m.morphTargetInfluences) this.faceMeshes.push(m)
    })
    this.hasArkit = this.faceMeshes.some((m) => 'browInnerUp' in m.morphTargetDictionary! && 'mouthSmileLeft' in m.morphTargetDictionary!)
    relaxArms(vrm)
    tuneMaterials(vrm.scene)
    this.frame()
    this.resize = new ResizeObserver(() => this.fit())
    this.resize.observe(node)
    this.fit()
    this.start()
  }

  static async create(node: HTMLElement, slot: ModelSlot, restingMood: AvatarMood): Promise<AvatarEngine> {
    const loader = new GLTFLoader()
    loader.setMeshoptDecoder(MeshoptDecoder)
    loader.register((parser) => new VRMLoaderPlugin(parser))
    const gltf = await loader.parseAsync(await modelBytes(slot.url), '')
    const vrm = gltf.userData.vrm as VRM | undefined
    if (!vrm) throw new Error('Not a VRM file: ' + slot.url)
    VRMUtils.removeUnnecessaryVertices(gltf.scene)
    VRMUtils.combineSkeletons(gltf.scene)
    VRMUtils.rotateVRM0(vrm) // VRM 0.x faces the other way
    vrm.scene.traverse((o) => {
      o.frustumCulled = false // morphing faces can pop out of their bounding boxes
    })
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO))
    renderer.setClearColor(0x000000, 0)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 0.92
    renderer.domElement.style.display = 'block'
    node.appendChild(renderer.domElement)
    // Crisper skin and hair at slight angles; costs almost nothing on any GPU.
    const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy())
    vrm.scene.traverse((o) => {
      const mesh = o as THREE.Mesh
      if (!mesh.isMesh) return
      for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as THREE.MeshStandardMaterial[]) {
        for (const tex of [m.map, m.normalMap, m.roughnessMap]) if (tex) tex.anisotropy = aniso
      }
    })
    const engine = new AvatarEngine(node, vrm, renderer)
    // Compile all shaders before the first frame, so the face never stutters when it first appears.
    await renderer.compileAsync(engine.scene, engine.camera).catch(() => undefined)
    engine.setMood(restingMood)
    // Start in the resting face, no fade-in.
    for (const e of EMOTIONS) engine.moodNow[e] = engine.moodTarget[e] ?? 0
    engine.arkitNow = Object.fromEntries(Object.entries(MOOD_ARKIT[restingMood]).map(([k, w]) => [k, w * engine.scale()]))
    return engine
  }

  /** intensity 0–1: how strong the feeling is in this situation (a cold vs a cancer result). */
  setMood(mood: AvatarMood, intensity = 0.6): void {
    this.mood = mood
    this.intensity = Math.max(0, Math.min(1, intensity))
    const k = this.scale()
    const mix = this.hasArkit ? {} : (MOOD_MIX[mood] ?? {})
    this.moodTarget = Object.fromEntries(Object.entries(mix).map(([e, w]) => [e, w * k]))
  }

  // Intensity → face strength: even "mild" stays visible (0.4), "very" reaches the full face.
  private scale(): number {
    return 0.4 + 0.6 * this.intensity
  }

  /** Mouth opening from P1's audioLevel (0–1). Ignored while a real stream drives the mouth. */
  setAudioLevel(level: number): void {
    if (!this.streamDriven) this.level = Math.max(0, Math.min(1, level))
  }

  /** Pause rendering while the avatar is off-screen or hidden (saves GPU/CPU for the call). */
  setVisible(visible: boolean): void {
    if (visible) this.start()
    else this.stop()
  }

  // ---- Real lip shapes from the patient's remote audio (P1: pc.ontrack → e.streams[0]) --------

  async attachStream(stream: MediaStream | null): Promise<void> {
    this.detachStream() // also bumps attachSeq
    const seq = this.attachSeq
    if (this.disposed || !stream || stream.getAudioTracks().length === 0) return
    const node = await this.headAudio()
    const ctx = this.audioCtx!
    if (ctx.state === 'suspended') await ctx.resume().catch(() => undefined)
    if (this.disposed || seq !== this.attachSeq) return
    // Chrome only feeds a remote WebRTC stream into Web Audio if a media element also uses it.
    // P1 already plays it through its own <audio>; this muted one just guarantees that.
    this.keepAlive = new Audio()
    this.keepAlive.muted = true
    this.keepAlive.srcObject = stream
    void this.keepAlive.play().catch(() => undefined)
    this.source = ctx.createMediaStreamSource(stream)
    this.source.connect(node) // HeadAudio has no output → no second copy of the voice
    this.streamDriven = true
    this.level = 0
  }

  detachStream(): void {
    this.attachSeq++
    this.source?.disconnect()
    this.source = null
    if (this.keepAlive) {
      this.keepAlive.srcObject = null
      this.keepAlive = null
    }
    if (this.streamDriven) {
      this.streamDriven = false
      this.visemes = {}
      this.onSpeaking?.(false)
    }
  }

  // Loads the HeadAudio worklet and model once; concurrent callers share the same promise.
  private headAudio(): Promise<HeadAudio> {
    this.headaudioReady ??= (async () => {
      const ctx = (this.audioCtx ??= new AudioContext())
      await ctx.audioWorklet.addModule(workletUrl)
      const node = new HeadAudio(ctx, {
        visemeMinMs: 100,
        visemeRampMs: 110,
        parameterData: { vadGateActiveDb: -40, vadGateInactiveDb: -60 },
      })
      await node.loadModel(modelUrl)
      node.onvalue = (key, value) => {
        if (this.streamDriven) this.visemes[key] = value
      }
      node.onended = () => {
        this.lastEnded = performance.now()
        this.onSpeaking?.(false)
      }
      node.onstarted = () => {
        if (!this.streamDriven) return // late event from audio that was already detached
        this.onSpeaking?.(true)
        if (performance.now() - this.lastEnded > 150) this.gazeOffset.set(0, 0, 0) // new sentence → look at the student
      }
      this.headaudio = node
      return node
    })()
    this.headaudioReady.catch(() => {
      this.headaudioReady = null // allow a retry on the next attach
    })
    return this.headaudioReady
  }

  // ---- Render loop -----------------------------------------------------------------------------

  private start(): void {
    if (this.running || this.disposed) return
    this.running = true
    this.clock.reset()
    const loop = (now: number) => {
      if (!this.running) return
      this.raf = requestAnimationFrame(loop)
      this.clock.update(now)
      this.sinceFrame += this.clock.getDelta()
      if (this.sinceFrame < 1 / FPS_CAP - 0.002) return
      const dt = Math.min(this.sinceFrame, 0.1)
      this.sinceFrame = 0
      this.tick(dt)
      this.renderer.render(this.scene, this.camera)
      this.adapt(now)
    }
    this.raf = requestAnimationFrame(loop)
  }

  // Every 2 s: below ~24 fps → render fewer pixels; steady 30 fps → render more (up to the screen's density).
  private adapt(now: number): void {
    if (!this.windowStart) {
      this.windowStart = now
      this.pixelRatio = this.renderer.getPixelRatio()
    }
    this.framesInWindow++
    const span = now - this.windowStart
    if (span < 2000) return
    const fps = (this.framesInWindow * 1000) / span
    this.framesInWindow = 0
    this.windowStart = now
    const best = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO)
    let next = this.pixelRatio
    if (fps < 24) next = Math.max(MIN_PIXEL_RATIO, this.pixelRatio - 0.25)
    else if (fps > 28.5 && this.pixelRatio < best) next = Math.min(best, this.pixelRatio + 0.25)
    if (next !== this.pixelRatio) {
      this.pixelRatio = next
      this.renderer.setPixelRatio(next)
      this.fit()
    }
  }

  private stop(): void {
    this.running = false
    this.windowStart = 0
    cancelAnimationFrame(this.raf)
  }

  private tick(dt: number): void {
    this.t += dt
    const em = this.vrm.expressionManager
    this.headaudio?.update(dt * 1000)

    // Mood: ease toward the target mix (~0.5 s), never snap.
    const kMood = 1 - Math.exp(-dt / 0.35)
    for (const e of EMOTIONS) {
      this.moodNow[e] += ((this.moodTarget[e] ?? 0) - this.moodNow[e]) * kMood
      em?.setValue(e, this.moodNow[e])
    }

    // Mouth: visemes from the stream, or audioLevel → "aa". Fast ease so it follows syllables.
    const target: Record<Mouth, number> = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 }
    if (this.streamDriven) {
      for (const [key, value] of Object.entries(this.visemes)) {
        const map = VISEME_TO_MOUTH[key]
        if (!map) continue
        for (const m of MOUTHS) target[m] += (map[m] ?? 0) * value
      }
    } else {
      target.aa = this.level * 0.8
      target.oh = this.level * 0.2
    }
    // Opens fast, closes a little slower (attack 35 ms / release 90 ms): follows syllables without the
    // chattering look of a mouth that snaps shut between every sound.
    const kOpen = 1 - Math.exp(-dt / 0.035)
    const kClose = 1 - Math.exp(-dt / 0.09)
    for (const m of MOUTHS) {
      const goal = Math.min(1, target[m]) * MOUTH_GAIN
      this.mouthNow[m] += (goal - this.mouthNow[m]) * (goal > this.mouthNow[m] ? kOpen : kClose)
      em?.setValue(m, this.mouthNow[m])
    }

    const behaviour = MOOD_BEHAVIOUR[this.mood] ?? { gazeY: 0, restless: 1 }

    // Blinks like people blink: about 12 a minute (more when restless), and asymmetric in time:
    // a fast close (~70 ms), a short hold, a slower opening (~160 ms). Symmetric blinks look robotic.
    this.nextBlink -= dt * behaviour.restless
    if (this.nextBlink <= 0 && this.blinkT < 0) {
      this.blinkT = 0
      this.nextBlink = 2.5 + Math.random() * 5
      if (Math.random() < 0.12) this.nextBlink = 0.35 // occasional double blink
    }
    let blink = 0
    if (this.blinkT >= 0) {
      this.blinkT += dt
      const t = this.blinkT
      if (t < 0.07) blink = easeInOut(t / 0.07)
      else if (t < 0.1) blink = 1
      else if (t < 0.26) blink = 1 - easeOut((t - 0.1) / 0.16)
      else this.blinkT = -1
    }
    em?.setValue('blink', blink)

    // Gaze: mostly at the student (the camera), short glances away now and then.
    this.nextGlance -= dt * behaviour.restless
    if (this.nextGlance <= 0) {
      const away = Math.random() < 0.35 * Math.min(1.6, behaviour.restless)
      this.gazeOffset.set(away ? (Math.random() - 0.5) * 0.5 : 0, away ? (Math.random() - 0.6) * 0.25 : 0, 0)
      this.nextGlance = away ? 0.6 + Math.random() * 1.2 : 2 + Math.random() * 4
    }
    this.gazeTarget.position.copy(this.camera.position).add(this.gazeOffset)
    this.gazeTarget.position.x += behaviour.gazeX ?? 0
    this.gazeTarget.position.y += behaviour.gazeY

    // Breathing and a slight, slow head sway (normalized bones, radians).
    const breathe = Math.sin(this.t * 2 * Math.PI * 0.22)
    if (this.bones.chest) this.bones.chest.rotation.x = breathe * 0.012
    if (this.bones.spine) this.bones.spine.rotation.x = breathe * 0.006
    if (this.bones.neck) {
      this.bones.neck.rotation.y = Math.sin(this.t * 0.37) * 0.035 + Math.sin(this.t * 0.11) * 0.02
      this.bones.neck.rotation.x = Math.sin(this.t * 0.29 + 1) * 0.02
      this.bones.neck.rotation.z = Math.sin(this.t * 0.23 + 2) * 0.015
    }

    // Take back last frame's mood shapes first: the VRM expression manager only resets the shapes
    // its own expressions use, so ours would otherwise pile up.
    for (const [mesh, applied] of this.arkitApplied) {
      const inf = mesh.morphTargetInfluences!
      for (const [i, w] of applied) inf[i] = Math.max(0, inf[i] - w)
      applied.clear()
    }

    this.vrm.update(dt)

    // ARKit mood face, eased (~0.5 s), added on top of what the VRM expressions set this frame.
    if (this.hasArkit) {
      // Critically damped spring (no overshoot, smooth start and stop) instead of a plain ease-out:
      // faces change like muscles, not like a fade.
      const target = MOOD_ARKIT[this.mood]
      const k = this.scale()
      const keys = new Set([...Object.keys(target), ...Object.keys(this.arkitNow)])
      for (const key of keys) {
        const [x, v] = smoothDamp(this.arkitNow[key] ?? 0, (target[key] ?? 0) * k, this.arkitVel[key] ?? 0, 0.28, dt)
        this.arkitNow[key] = x
        this.arkitVel[key] = v
      }
      for (const mesh of this.faceMeshes) {
        const dict = mesh.morphTargetDictionary!
        const inf = mesh.morphTargetInfluences!
        let applied = this.arkitApplied.get(mesh)
        if (!applied) this.arkitApplied.set(mesh, (applied = new Map()))
        for (const [k, w] of Object.entries(this.arkitNow)) {
          const i = dict[k]
          if (i === undefined || w <= 0.001) continue
          const next = Math.min(1, inf[i] + w)
          applied.set(i, next - inf[i])
          inf[i] = next
        }
      }
    }
  }

  // ---- Camera -----------------------------------------------------------------------------------

  // Framing: face view, centred on the face. Works for normal and big-headed (stylised) models:
  // the head's size is measured from the neck bone to the top of the model.
  private headCenterY = 1.5
  private headSize = 0.25

  private frame(): void {
    this.vrm.scene.updateMatrixWorld(true)
    const h = this.vrm.humanoid
    const p = new THREE.Vector3()
    const neck = h.getNormalizedBoneNode('neck') ?? h.getNormalizedBoneNode('head')
    neck?.getWorldPosition(p)
    const neckY = neck ? p.y : 1.4
    const box = new THREE.Box3().setFromObject(this.vrm.scene)
    const top = Number.isFinite(box.max.y) ? box.max.y : neckY + 0.25
    this.headSize = Math.max(0.15, top - neckY)
    this.headCenterY = neckY + this.headSize * 0.45
  }

  private fit(): void {
    const w = Math.max(1, this.node.clientWidth)
    const h = Math.max(1, this.node.clientHeight)
    this.renderer.setSize(w, h, false)
    this.renderer.domElement.style.width = '100%'
    this.renderer.domElement.style.height = '100%'
    this.camera.aspect = w / h
    // Face view: head, neck and the top of the shoulders (~1.6 head-heights); narrow boxes move back.
    const visible = this.headSize * 1.6
    const fov = THREE.MathUtils.degToRad(this.camera.fov)
    let dist = visible / 2 / Math.tan(fov / 2)
    if (this.camera.aspect < 0.8) dist /= this.camera.aspect / 0.8
    const lookY = this.headCenterY - this.headSize * 0.18
    this.camera.position.set(0, lookY + this.headSize * 0.08, dist)
    this.camera.lookAt(0, lookY, 0)
    this.camera.updateProjectionMatrix()
  }


  // ---- Visible sign: a few-days-old bruise on the cheekbone (one demo case) -----------------------
  // Painted into a copy of the skin texture, so it follows skinning and every expression and costs
  // nothing per frame. Placement is found on the model itself (below the patient's left eye), so it
  // works for all six models. setBruise(false) restores the original texture.
  private bruise: { mat: THREE.Material & { map: THREE.Texture | null }; original: THREE.Texture; tex: THREE.Texture } | null = null

  setBruise(on: boolean): void {
    if (this.disposed || on === !!this.bruise) return
    if (!on) {
      const b = this.bruise!
      b.mat.map = b.original
      b.mat.needsUpdate = true
      b.tex.dispose()
      this.bruise = null
      return
    }
    try {
      this.bruise = paintBruise(this.vrm)
    } catch (err) {
      console.warn('[avatar] bruise not painted:', err)
    }
  }

  dispose(): void {
    if (this.disposed) return
    if (this.bruise) this.setBruise(false)
    this.detachStream()
    this.disposed = true
    this.onSpeaking = null
    this.stop()
    this.resize.disconnect()
    this.headaudio?.disconnect()
    void this.audioCtx?.close().catch(() => undefined)
    VRMUtils.deepDispose(this.vrm.scene)
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }
}

// VRM models load in a T-pose. Bring the arms down to a relaxed, seated-looking pose.
function relaxArms(vrm: VRM): void {
  const h = vrm.humanoid
  // rotateVRM0 turns VRM 0.x models round, which mirrors the sign of these rotations.
  const k = vrm.meta?.metaVersion === '0' ? -1 : 1
  const set = (name: Parameters<typeof h.getNormalizedBoneNode>[0], x: number, y: number, z: number) => {
    const b = h.getNormalizedBoneNode(name)
    if (b) b.rotation.set(x, y * k, z * k)
  }
  set('leftUpperArm', 0, 0, -1.2)
  set('rightUpperArm', 0, 0, 1.2)
  set('leftLowerArm', 0, 0.25, -0.1)
  set('rightLowerArm', 0, -0.25, 0.1)
}

// The teeth of these models sit a little too far back and up: when talking, the inside of the upper
// lip covers the upper row and only the lower row shows (looked like a denture). Nudge the whole set
// forward and down a few millimetres (bind pose; the mouth's morph targets are relative and still work).
const TEETH_OFFSET = { y: -0.0015, z: 0.002 } // metres

function nudgeTeeth(mesh: THREE.Mesh): void {
  mesh.geometry.translate(0, TEETH_OFFSET.y, TEETH_OFFSET.z)
}

// The "brown" iris texture of these models is red-brown and looked bloodshot. Pull the excess red
// towards a neutral dark brown; blue/green irises and the white of the eye are unaffected.
function neutraliseRedIris(m: THREE.MeshStandardMaterial): void {
  m.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <map_fragment>',
      `#include <map_fragment>
      float redExcess = max(0.0, diffuseColor.r - diffuseColor.g);
      diffuseColor.r -= redExcess * 0.55;
      diffuseColor.b += redExcess * 0.05;`,
    )
  }
  m.customProgramCacheKey = () => 'bedside-iris'
  m.needsUpdate = true
}

// Only the face is shown, so nothing below the shoulders needs drawing.
const HIDDEN_BELOW = /shoe|boot|pants|trouser|skirt|shorts|sock/i

// Material fixes for the Avatar Maker models:
// - eyelashes, eyebrows and hair use cut-out transparency, which shows jagged, spidery edges; with
//   alpha-to-coverage the GPU smooths them using the canvas's multisampling;
// - teeth: upper row lowered so both rows show when talking, ivory; mouth interior darker;
// - eyes get a slightly wet, less flat look;
// - eyebrows: see below.
function tuneMaterials(root: THREE.Object3D): void {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    if (HIDDEN_BELOW.test(mesh.name)) {
      mesh.visible = false
      return
    }
    const list = Array.isArray(mesh.material) ? mesh.material : [mesh.material]
    for (const m of list as THREE.MeshStandardMaterial[]) {
      const name = (m.name || mesh.name).toLowerCase()
      const fine = name.includes('brow') || name.includes('lash')
      if (fine) {
        // Brows and lashes: soft blended edges instead of a hard cut-out (no jagged, spidery look on
        // any GPU), not writing depth so they never hide each other or the eyes.
        // Keep a small cut-off: the lash texture has a faint dark halo that, fully blended, smudges the
        // lids (visible on blinks).
        m.alphaTest = name.includes('lash') ? 0.3 : 0.12
        m.transparent = true
        m.depthWrite = false
      } else if (m.alphaTest > 0) {
        // Hair: cut-out at 0.5 (no sorting artefacts), edges smoothed by alpha-to-coverage + MSAA.
        m.alphaTest = 0.5
        m.alphaToCoverage = true
        m.transparent = false
        m.depthWrite = true
        // Hair cards look like plastic under strong room reflections: matte them down.
        m.roughness = Math.max(m.roughness, 0.85)
        m.envMapIntensity = 0.35
      }
      if (name.includes('brow')) {
        // Eyebrows are thin cards on the skin: draw them flat and matte, nudged towards the camera so
        // they don't flicker into the forehead or look like a second, shiny brow.
        m.roughness = 1
        m.metalness = 0
        m.envMapIntensity = 0
        // Brows take the hair colour; blonde/grey brows came out greenish or white. Real brows are a
        // little darker than the hair.
        m.color?.multiplyScalar(0.62)
        m.polygonOffset = true
        m.polygonOffsetFactor = -1
        m.polygonOffsetUnits = -2
        mesh.renderOrder = 1
      } else if (name.includes('teeth')) {
        // Natural ivory instead of pure white; position fixed by nudgeTeeth (see below).
        nudgeTeeth(mesh)
        m.color?.setRGB(0.86, 0.82, 0.75)
        m.roughness = 0.45
        m.envMapIntensity = 0.4
      } else if (name.includes('tongue')) {
        m.color?.setRGB(0.2, 0.09, 0.09) // mouth interior in shadow
        m.roughness = 0.9
        m.envMapIntensity = 0
      } else if (name.includes('eye') && !name.includes('lash') && !name.includes('brow')) {
        m.roughness = 0.25
        neutraliseRedIris(m)
      }
      m.needsUpdate = true
    }
  })
}

const easeInOut = (t: number) => t * t * (3 - 2 * t)
const easeOut = (t: number) => 1 - (1 - t) * (1 - t)

// Critically damped spring towards a target (Game Programming Gems 4, "smoothDamp").
function smoothDamp(current: number, target: number, velocity: number, smoothTime: number, dt: number): [number, number] {
  const omega = 2 / smoothTime
  const x = omega * dt
  const exp = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x)
  const change = current - target
  const temp = (velocity + omega * change) * dt
  const v = (velocity - omega * temp) * exp
  return [target + (change + temp) * exp, v]
}

function paintBruise(vrm: VRM) {
  vrm.scene.updateMatrixWorld(true)
  let body: THREE.SkinnedMesh | null = null
  vrm.scene.traverse((o) => {
    const m = o as THREE.SkinnedMesh
    const mat = m.material as THREE.MeshStandardMaterial | undefined
    if (!body && m.isMesh && /body/i.test(m.name) && mat && !Array.isArray(mat) && mat.map) body = m
  })
  if (!body) throw new Error('no skin mesh')
  const mesh = body as THREE.SkinnedMesh
  const mat = mesh.material as THREE.Material & { map: THREE.Texture | null }
  const original = mat.map!
  const img = original.image as CanvasImageSource & { width: number; height: number }

  // Target: on the cheekbone, below and slightly outside the patient's left eye.
  const eye = vrm.humanoid.getNormalizedBoneNode('leftEye') ?? vrm.humanoid.getNormalizedBoneNode('head')
  if (!eye) throw new Error('no eye/head bone')
  const e = eye.getWorldPosition(new THREE.Vector3())
  const head = vrm.humanoid.getNormalizedBoneNode('head')?.getWorldPosition(new THREE.Vector3()) ?? new THREE.Vector3()
  const out = Math.sign(e.x - head.x) || 1 // away from the nose, towards the ear
  const target = new THREE.Vector3(e.x + out * 0.016, e.y - 0.024, e.z)

  const geo = mesh.geometry
  const uv = geo.getAttribute('uv') as THREE.BufferAttribute
  const n = geo.getAttribute('position').count
  const p = new THREE.Vector3()
  const world: THREE.Vector3[] = new Array(n)
  let best = -1
  let bestZ = -Infinity
  for (let i = 0; i < n; i++) {
    mesh.getVertexPosition(i, p)
    const w = mesh.localToWorld(p.clone())
    world[i] = w
    if (Math.abs(w.x - target.x) < 0.012 && Math.abs(w.y - target.y) < 0.012 && w.z > bestZ) {
      bestZ = w.z
      best = i
    }
  }
  if (best < 0) throw new Error('cheek not found')
  const c = world[best]
  const cu = uv.getX(best)
  const cv = uv.getY(best)
  // texture pixels per metre around the cheek (median over nearby vertices)
  const ratios: number[] = []
  for (let i = 0; i < n; i++) {
    const d = world[i].distanceTo(c)
    if (d > 0.005 && d < 0.03 && world[i].z > c.z - 0.02) {
      ratios.push(Math.hypot(uv.getX(i) - cu, uv.getY(i) - cv) / d)
    }
  }
  if (ratios.length < 3) throw new Error('too few neighbours')
  ratios.sort((a, b) => a - b)
  const uvPerMetre = ratios[Math.floor(ratios.length / 2)]

  const canvas = document.createElement('canvas')
  canvas.width = img.width
  canvas.height = img.height
  const g = canvas.getContext('2d')!
  g.drawImage(img, 0, 0)
  const x = cu * canvas.width
  const y = cv * canvas.height // glTF textures are not flipped: uv (0,0) = top-left
  const r = 0.02 * uvPerMetre * canvas.width // ~2 cm radius on the face
  const blot = (dx: number, dy: number, rx: number, ry: number, stops: [number, string][]) => {
    g.save()
    g.translate(x + dx * r, y + dy * r)
    g.scale(rx, ry)
    const grad = g.createRadialGradient(0, 0, 0, 0, 0, r)
    for (const [o, col] of stops) grad.addColorStop(o, col)
    g.fillStyle = grad
    g.beginPath()
    g.arc(0, 0, r, 0, Math.PI * 2)
    g.fill()
    g.restore()
  }
  g.globalCompositeOperation = 'multiply'
  // yellow-green rim (healing edge), then purple body, then a darker blue-violet core
  blot(0, 0, 1.35, 1.0, [[0, 'rgba(205,190,120,0.55)'], [0.7, 'rgba(215,205,150,0.35)'], [1, 'rgba(255,255,255,0)']])
  blot(-0.05, 0.02, 1.05, 0.78, [[0, 'rgba(120,70,125,0.75)'], [0.6, 'rgba(150,95,140,0.45)'], [1, 'rgba(255,255,255,0)']])
  blot(0.12, -0.05, 0.55, 0.42, [[0, 'rgba(75,50,105,0.65)'], [1, 'rgba(255,255,255,0)']])
  blot(-0.35, 0.12, 0.35, 0.3, [[0, 'rgba(95,60,115,0.5)'], [1, 'rgba(255,255,255,0)']])

  const tex = new THREE.CanvasTexture(canvas)
  tex.flipY = original.flipY
  tex.colorSpace = original.colorSpace
  tex.wrapS = original.wrapS
  tex.wrapT = original.wrapT
  tex.channel = original.channel
  tex.anisotropy = original.anisotropy
  tex.needsUpdate = true
  mat.map = tex
  mat.needsUpdate = true
  return { mat, original, tex }
}
