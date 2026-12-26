import { useImperativeHandle, useRef, useState, type ReactNode, type Ref } from 'react'

export interface SheetHandle {
  /** Lowers the sheet, so that the map can be seen. */
  lower: () => void
}

/** How far up the sheet goes with one press, as a part of the screen. As in styles.css. */
const HALF = 0.45

/**
 * On a phone, a sheet over the map that is dragged up for more. It is an ordinary scrolling area
 * with places where it rests, so dragging feels the same as anywhere else on the phone. On wider
 * screens it is only the panel beside the map.
 */
export function Sheet({ ref, children }: { ref: Ref<SheetHandle>; children: ReactNode }) {
  const panel = useRef<HTMLElement>(null)
  const [isRaised, setIsRaised] = useState(false)

  function moveTo(top: number) {
    const isStill = matchMedia('(prefers-reduced-motion: reduce)').matches
    panel.current?.scrollTo({ top, behavior: isStill ? 'instant' : 'smooth' })
  }

  useImperativeHandle(ref, () => ({
    lower: () => {
      moveTo(0)
    },
  }))

  return (
    <main
      ref={panel}
      className="panel"
      onScroll={(event) => {
        setIsRaised(event.currentTarget.scrollTop > window.innerHeight * (HALF / 2))
      }}
    >
      <span className="sheet-rest" />
      <span className="sheet-rest sheet-rest-half" />
      <div className="sheet">
        <button
          type="button"
          className="sheet-handle"
          aria-expanded={isRaised}
          onClick={() => {
            moveTo(isRaised ? 0 : window.innerHeight * HALF)
          }}
        >
          {isRaised ? 'Show map' : 'Show details'}
        </button>
        {children}
      </div>
    </main>
  )
}
