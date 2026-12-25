import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(cleanup)

// jsdom has no layout, so it cannot scroll.
Element.prototype.scrollIntoView = () => undefined
