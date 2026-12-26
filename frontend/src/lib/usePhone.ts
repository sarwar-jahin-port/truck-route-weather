import { useSyncExternalStore } from 'react'

// As in styles.css, where wider screens put the panel beside the map.
const PHONE = '(max-width: 719px)'

function subscribe(onChange: () => void): () => void {
  const query = matchMedia(PHONE)
  query.addEventListener('change', onChange)
  return () => {
    query.removeEventListener('change', onChange)
  }
}

/** Whether the map fills the screen, with everything else on top of it. */
export function usePhone(): boolean {
  return useSyncExternalStore(subscribe, () => matchMedia(PHONE).matches)
}
