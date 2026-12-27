import type { Plan } from '../api/types'
import recording from './recordings/sacramento-reno.json'

/**
 * A real answer from 2026-12-26, for a trip through a winter storm the same day. It has every risk
 * level on its routes from Low to Severe, and the storm is over four hours later.
 */
export const recordedPlan = recording as unknown as Plan
