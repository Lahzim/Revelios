// Minimal type declarations for HeadAudio (it ships no types). Only what engine.ts uses.

declare module '@met4citizen/headaudio/modules/headaudio.mjs' {
  export class HeadAudio extends AudioWorkletNode {
    constructor(audioCtx: AudioContext, options?: Record<string, unknown>)
    loadModel(url: string): Promise<void>
    update(dt: number): void
    onvalue: ((key: string, value: number) => void) | null
    onstarted: ((data: unknown) => void) | null
    onended: ((data: unknown) => void) | null
  }
}
