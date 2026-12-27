/** Below this many frames a second, moving weather is a distraction and the map feels stuck. */
const LOWEST_RATE = 20
/** Terrain and names of places load first, which is slow for a moment on any device. */
const GRACE_MS = 4000
const PERIOD_MS = 1500
const SLOW_PERIODS = 3

/** Decides when a device is too slow for the 3D view: several slow periods, one after another. */
export class FrameWatch {
  private started: number | null = null
  private periodStart = 0
  private frames = 0
  private slowPeriods = 0

  /** Call for each frame while something moves. True once the view has stayed slow. */
  frame(now: number): boolean {
    this.started ??= now
    if (now - this.started < GRACE_MS) {
      this.periodStart = now
      this.frames = 0
      return false
    }
    this.frames++
    const passed = now - this.periodStart
    if (passed < PERIOD_MS) return false
    const isSlow = (this.frames * 1000) / passed < LOWEST_RATE
    this.slowPeriods = isSlow ? this.slowPeriods + 1 : 0
    this.periodStart = now
    this.frames = 0
    return this.slowPeriods >= SLOW_PERIODS
  }

  /** Call when frames stop for another reason, such as a hidden tab or a view with no motion. */
  pause(): void {
    this.started = null
    this.slowPeriods = 0
  }
}
