import { useQuery } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'

import { searchPlaces } from '../../api/client'
import type { Place } from '../../api/types'

const SEARCH_DELAY_MS = 300
const MIN_LETTERS = 2

interface Props {
  label: string
  value: Place | null
  error?: string | undefined
  onChange: (place: Place | null) => void
}

/** A text field that searches for places. Only a place from the list counts as an answer. */
export function PlaceField({ label, value, error, onChange }: Props) {
  const id = useId()
  const [typed, setTyped] = useState<string | null>(null)
  const [isOpen, setIsOpen] = useState(false)
  const [active, setActive] = useState(0)
  const list = useRef<HTMLUListElement>(null)

  const text = typed ?? value?.name ?? ''
  const query = useDelayed(typed?.trim() ?? '', SEARCH_DELAY_MS)
  const search = useQuery({
    queryKey: ['places', query.toLowerCase()],
    queryFn: ({ signal }) => searchPlaces(query, signal),
    enabled: isOpen && query.length >= MIN_LETTERS,
    staleTime: Infinity,
    retry: false,
  })
  const isWaiting = query !== typed?.trim() || search.isFetching
  const places = isWaiting ? [] : (search.data ?? [])
  const showList = isOpen && (typed?.trim().length ?? 0) >= MIN_LETTERS

  function choose(place: Place) {
    onChange(place)
    setTyped(null)
    setIsOpen(false)
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape') setIsOpen(false)
    if (!showList || !places.length) return
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (step) {
      event.preventDefault()
      const next = (active + step + places.length) % places.length
      setActive(next)
      list.current?.children[next]?.scrollIntoView({ block: 'nearest' })
    }
    const place = places[active]
    if (event.key === 'Enter' && place) {
      event.preventDefault()
      choose(place)
    }
  }

  let status = ''
  if (showList) {
    if (isWaiting) status = 'Searching…'
    else if (search.error) status = search.error.message
    else if (!places.length) status = 'Nothing found. Try the city and state, or a ZIP code.'
  }

  return (
    <div className="field place-field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        role="combobox"
        autoComplete="off"
        spellCheck={false}
        placeholder="City or ZIP code"
        aria-expanded={showList && places.length > 0}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={
          showList && places.length ? `${id}-option-${String(active)}` : undefined
        }
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : undefined}
        value={text}
        onChange={(event) => {
          setTyped(event.target.value)
          setIsOpen(true)
          setActive(0)
          onChange(null)
        }}
        onFocus={(event) => {
          event.target.select()
          setIsOpen(true)
        }}
        onBlur={() => {
          setIsOpen(false)
        }}
        onKeyDown={onKeyDown}
      />
      {showList && (
        <div className="place-list">
          <ul ref={list} id={`${id}-list`} role="listbox" aria-label={label}>
            {places.map((place, index) => (
              <li
                key={`${String(place.lat)},${String(place.lon)}`}
                id={`${id}-option-${String(index)}`}
                role="option"
                aria-selected={index === active}
                // Keeps the focus in the field, which would otherwise close the list too early.
                onMouseDown={(event) => {
                  event.preventDefault()
                }}
                onClick={() => {
                  choose(place)
                }}
              >
                {place.name}
              </li>
            ))}
          </ul>
          {status && <p>{status}</p>}
        </div>
      )}
      <span className="visually-hidden" role="status">
        {status || (showList ? `${String(places.length)} places found` : '')}
      </span>
      {error && (
        <p id={`${id}-error`} className="field-error">
          {error}
        </p>
      )}
    </div>
  )
}

function useDelayed(value: string, delayMs: number): string {
  const [delayed, setDelayed] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => {
      setDelayed(value)
    }, delayMs)
    return () => {
      clearTimeout(timer)
    }
  }, [value, delayMs])
  return delayed
}
