import { useCallback, useEffect, useRef, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { cleanReason, formatDateTime, one, percent } from '../lib/format.js'
import { deleteGateChecks, photoLinks } from '../lib/gateChecks.js'
import { navigate } from '../lib/routes.js'
import ManualOpen from '../components/ManualOpen.jsx'
import { ConfirmBox, DecisionTag, EmptyState, ErrorBanner, LoadingState, PageHeader, PlateBox, RefreshButton, Toast } from '../components/ui.jsx'

export function PhotoPlaceholder() {
  return <span className="photo-placeholder">No photo stored</span>
}

export default function ReviewQueue({ isAdmin = false }) {
  const [cases, setCases] = useState([])
  const [photos, setPhotos] = useState({})
  const [selected, setSelected] = useState(() => new Set())
  const [loading, setLoading] = useState(true)
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [pending, setPending] = useState(null) // gate checks waiting for "Delete" in the confirm box

  const photoKey = useRef('') // the photo paths the current links are for

  // Open reviews are review rows with no final decision yet, oldest gate check first.
  // silent = the background refresh: no loading state, keeps the ticked rows.
  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    const { data, error: queryError } = await supabase
      .from('gate_events')
      .select('id, occurred_at, plate_number, confidence, decision, decision_reason, photo_path, parking_lots(name), security_reviews!inner(id, final_decision)')
      .is('security_reviews.final_decision', null)
      .order('occurred_at', { ascending: true })
    if (queryError) {
      if (!silent) {
        setError(queryError.message)
        setCases([])
      }
    } else {
      const rows = data ?? []
      setError('')
      setCases(rows)
      const paths = rows.map((event) => event.photo_path)
      const key = paths.join('|')
      if (!silent || key !== photoKey.current) {          // new signed photo links only when the photos changed
        setPhotos(await photoLinks(paths))
        photoKey.current = key
      }
      const ids = new Set(rows.map((event) => event.id))
      setSelected((current) => (silent ? new Set([...current].filter((id) => ids.has(id))) : new Set()))
    }
    if (!silent) setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])
  // Live list: a car sent to security at the gate shows up within a few seconds.
  useEffect(() => {
    const timer = window.setInterval(() => load(true), 4000)
    return () => window.clearInterval(timer)
  }, [load])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(''), 2500)
    return () => clearTimeout(timer)
  }, [toast])

  function toggle(id) {
    setSelected((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  function remove(events) {
    if (events.length) setPending(events)
  }

  async function confirmRemove() {
    setDeleting(true)
    const result = await deleteGateChecks(pending)
    setDeleting(false)
    setPending(null)
    if (result.error) return setError(result.error)
    setToast(`Deleted ${result.deleted} gate check${result.deleted === 1 ? '' : 's'}`)
    load()
  }

  const allSelected = cases.length > 0 && selected.size === cases.length
  const chosen = cases.filter((event) => selected.has(event.id))

  return (
    <>
      {toast && <Toast>{toast}</Toast>}
      {pending && (
        <ConfirmBox
          message={`Delete ${pending.length === 1 ? 'this gate check' : `these ${pending.length} gate checks`}, with their reviews and photos? This cannot be undone.`}
          busy={deleting}
          onConfirm={confirmRemove}
          onCancel={() => setPending(null)}
        />
      )}
      <PageHeader eyebrow="SECURITY" title="Reviews waiting" count={loading ? undefined : cases.length} subtitle="Gate checks the system could not decide on its own. Oldest first · updates live.">
        {isAdmin && cases.length > 0 && (
          <>
            <button type="button" className="danger-button" disabled={deleting || !chosen.length} onClick={() => remove(chosen)}>
              {deleting ? 'Deleting…' : `Delete selected${chosen.length ? ` (${chosen.length})` : ''}`}
            </button>
            <button type="button" className="secondary-button" disabled={deleting} onClick={() => remove(cases)}>Delete all open</button>
          </>
        )}
        <RefreshButton onClick={() => load()} busy={loading} />
      </PageHeader>
      <ManualOpen />
      {error && <ErrorBanner title="Something went wrong." detail={error} onRetry={() => load()} />}
      <div className="table-card">
        {loading && !cases.length ? (
          <LoadingState>Loading reviews…</LoadingState>
        ) : !error && cases.length === 0 ? (
          <EmptyState>No reviews waiting. New ones appear here.</EmptyState>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {isAdmin && <th className="cell-check"><input type="checkbox" aria-label="Select all" checked={allSelected} onChange={() => setSelected(allSelected ? new Set() : new Set(cases.map((event) => event.id)))} /></th>}
                <th>Time</th><th>Photo</th><th>Plate read</th><th>Confidence</th><th>Reason</th><th>Type</th><th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {cases.map((event) => {
                const review = one(event.security_reviews)
                const photo = photos[event.photo_path]
                return (
                  <tr key={event.id}>
                    {isAdmin && <td className="cell-check"><input type="checkbox" aria-label={`Select ${event.plate_number}`} checked={selected.has(event.id)} onChange={() => toggle(event.id)} /></td>}
                    <td data-label="Time" className="cell-nowrap">{formatDateTime(event.occurred_at)}</td>
                    <td data-label="Photo">{photo ? <img className="photo-thumb" src={photo} alt={`Gate photo of ${event.plate_number}`} /> : <PhotoPlaceholder />}</td>
                    <td data-label="Plate read"><PlateBox plate={event.plate_number} /></td>
                    <td data-label="Confidence" className="confidence-low">{percent(event.confidence)}</td>
                    <td data-label="Reason">{cleanReason(event.decision_reason)}</td>
                    <td data-label="Type"><DecisionTag decision={event.decision} /></td>
                    <td className="cell-right cell-nowrap">
                      <button type="button" className="secondary-button small-button" onClick={() => navigate('reviews', review.id)} aria-label={`Open review for ${event.plate_number}`}>Open</button>
                      {isAdmin && <button type="button" className="danger-button small-button row-delete" disabled={deleting} onClick={() => remove([event])} aria-label={`Delete gate check for ${event.plate_number}`}>Delete</button>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
