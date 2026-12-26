import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(cleanup)

// jsdom has no layout, so it cannot scroll.
Element.prototype.scrollIntoView = () => undefined

// It has no screen either. Tests see the wide layout.
window.matchMedia = (media) =>
  Object.assign(new EventTarget(), { matches: false, media }) as unknown as MediaQueryList
