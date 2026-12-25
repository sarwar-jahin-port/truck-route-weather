import type { Plan } from '../api/types'
import recording from './recordings/sacramento-reno.json'

/**
 * A real answer from 2026-12-25, for a trip through a winter storm the next day. It has every
 * risk level except Unknown, and one of its routes has No Travel miles.
 */
export const recordedPlan = recording as unknown as Plan
