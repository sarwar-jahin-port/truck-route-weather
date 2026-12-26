import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  onClose: () => void
  children: ReactNode
}

/** The trip form as a page of its own. The browser keeps the focus inside, and Back closes it. */
export function TripDialog({ onClose, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    dialog.current?.showModal()
  }, [])
  return (
    <dialog ref={dialog} className="trip-dialog" aria-labelledby="trip-title" onClose={onClose}>
      <div className="trip-dialog-top">
        <button type="button" aria-label="Back to the map" onClick={onClose}>
          <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M20 12H5m6-7-7 7 7 7" />
          </svg>
        </button>
        <h2 id="trip-title" tabIndex={-1} autoFocus>
          Plan your trip
        </h2>
      </div>
      {children}
    </dialog>
  )
}
