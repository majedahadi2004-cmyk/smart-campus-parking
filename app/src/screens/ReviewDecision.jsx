import { useCallback, useEffect, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { api } from '../lib/api.js'
import { cleanReason, formatClock, formatDateOnly, formatDateTime, monthYear, normalizePlate, one, percent, todayLocal } from '../lib/format.js'
import { deleteGateChecks, photoLinks } from '../lib/gateChecks.js'
import { navigate } from '../lib/routes.js'
import { ConfirmBox, DecisionTag, ErrorBanner, LoadingState, Toast } from '../components/ui.jsx'

function describePermit(plate, permit) {
  const today = todayLocal()
  if (permit.valid_until < today) return `${plate} · ${permit.permit_type} permit expired ${formatDateOnly(permit.valid_until)}`
  if (permit.status !== 'active') return `${plate} · ${permit.permit_type} permit ${permit.status}`
  return `${plate} · ${permit.permit_type} permit valid until ${monthYear(permit.valid_until)}`
}

// Looks up the plate in registered vehicles and in visitor passes valid now.
async function findMatch(plate) {
  if (!plate) return { text: 'Enter a plate to look for a match.', found: false }
  const now = new Date().toISOString()
  const [vehicles, passes] = await Promise.all([
    supabase.from('vehicles').select('plate_number, vehicle_permits(permit_type, status, valid_from, valid_until)').eq('plate_number', plate).limit(1),
    supabase.from('visitor_passes').select('plate_number, valid_until').eq('plate_number', plate).lte('valid_from', now).gte('valid_until', now).limit(1),
  ])
  if (vehicles.error || passes.error) return { text: `Could not look up the plate: ${(vehicles.error || passes.error).message}`, found: false }
  const vehicle = vehicles.data?.[0]
  const pass = passes.data?.[0]
  const lines = []
  if (vehicle) {
    const permits = [...(vehicle.vehicle_permits || [])].sort((a, b) => (a.valid_until < b.valid_until ? 1 : -1))
    lines.push(permits.length ? describePermit(vehicle.plate_number, permits[0]) : `${vehicle.plate_number} · registered, no permit`)
  }
  if (pass) lines.push(`${pass.plate_number} · visitor pass valid until ${formatDateTime(pass.valid_until)}`)
  return lines.length ? { text: lines.join(' · also '), found: true } : { text: 'No match found.', found: false }
}

export default function ReviewDecision({ reviewId, user, isAdmin = false }) {
  const [review, setReview] = useState(null)
  const [photo, setPhoto] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [plate, setPlate] = useState('')
  const [note, setNote] = useState('')
  const [match, setMatch] = useState(null)
  const canCorrect = true // decide_review (database/review_plate_correction.sql) is installed
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [toast, setToast] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    const { data, error: queryError } = await supabase
      .from('security_reviews')
      .select('id, final_decision, notes, reviewed_at, gate_events(id, plate_number, confidence, decision, decision_reason, occurred_at, photo_path, parking_lots(name))')
      .eq('id', reviewId)
      .maybeSingle()
    if (queryError) setError(queryError.message)
    else if (!data) setError('This review could not be found.')
    else {
      setError('')
      setReview(data)
      setPlate(one(data.gate_events)?.plate_number || '')
      const path = one(data.gate_events)?.photo_path
      setPhoto(path ? (await photoLinks([path]))[path] || '' : '')
    }
    setLoading(false)
  }, [reviewId])

  useEffect(() => { load() }, [load])

  // Refresh the possible match as the officer edits the plate.
  useEffect(() => {
    let active = true
    const timer = setTimeout(async () => {
      const result = await findMatch(normalizePlate(plate))
      if (active) setMatch(result)
    }, 300)
    return () => { active = false; clearTimeout(timer) }
  }, [plate])

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => navigate('reviews'), 2500)
    return () => clearTimeout(timer)
  }, [toast])

  async function decide(decision) {
    setSaving(true)
    setSaveError('')
    const event = one(review.gate_events)
    const corrected = normalizePlate(plate)
    const trimmedNote = note.trim() || null
    // The server checks the role (admin or security) and saves the decision.
    // 409 means another officer decided the case first.
    let saved = true
    try {
      await api(`/reviews/${review.id}/decision`, {
        method: 'POST',
        body: { decision, note: trimmedNote, corrected_plate: corrected && corrected !== event.plate_number ? corrected : null },
      })
    } catch (err) {
      if (err.status !== 409) {
        setSaving(false)
        return setSaveError(err.message)
      }
      saved = false
    }
    setSaving(false)
    setToast(saved
      ? `✔ Decision saved · ${decision === 'allow' ? 'Gate opening' : 'Barrier stays down'}`
      : 'Another officer already decided this case')
  }

  async function removeCheck() {
    setSaving(true)
    const result = await deleteGateChecks([one(review.gate_events)])
    setSaving(false)
    setConfirmDelete(false)
    if (result.error) return setSaveError(result.error)
    setToast('Gate check deleted')
  }

  if (loading) return <LoadingState>Loading the review…</LoadingState>
  if (error) return <><a className="back-link" href="#/reviews">← Back to reviews</a><ErrorBanner title="Couldn’t load this review." detail={error} onRetry={load} /></>

  const event = one(review.gate_events)
  const decided = Boolean(review.final_decision)
  const isInspect = event.decision === 'inspect'

  return (
    <>
      {toast && <Toast>{toast}</Toast>}
      <a className="back-link" href="#/reviews">← Back to reviews</a>
      <div className="review-layout">
        <article className="card review-photo-card">
          {photo
            ? <a href={photo} target="_blank" rel="noreferrer"><img className="review-photo-img" src={photo} alt={`Gate photo of ${event.plate_number}`} /></a>
            : <div className="review-photo"><div><strong>No photo stored</strong><br /><span>Only photos from checks that went to review are kept, and they are deleted once the review is decided or after 30 days.</span></div></div>}
          <p className="review-caption">Captured {formatClock(event.occurred_at, true)} · {formatDateOnly(event.occurred_at.slice(0, 10))} · Gate camera{one(event.parking_lots)?.name ? ` · ${one(event.parking_lots).name}` : ''}</p>
          {isAdmin && <button type="button" className="danger-button small-button review-delete" onClick={() => setConfirmDelete(true)} disabled={saving || Boolean(toast)}>Delete this gate check</button>}
          {confirmDelete && <ConfirmBox message="Delete this gate check, with its review and photo? This cannot be undone." busy={saving} onConfirm={removeCheck} onCancel={() => setConfirmDelete(false)} />}
        </article>

        <article className="card review-form-card">
          <h2>{isInspect ? 'Inspect vehicle' : 'Review gate check'} <DecisionTag decision={event.decision} /></h2>
          <p className="muted" style={{ marginBottom: 16 }}>{cleanReason(event.decision_reason)}</p>

          <label className="field">
            <span>Plate read{canCorrect && !decided ? ' (edit if needed)' : ''}</span>
            <input className="text-input" value={plate} onChange={(e) => setPlate(e.target.value)} readOnly={!canCorrect || decided} maxLength={32} />
            {!canCorrect && !decided && <span className="field-hint">Correcting the plate needs a database update (review_plate_correction.sql). Until then the plate is read-only.</span>}
          </label>
          <div className="read-row"><span>Read confidence</span><strong>{percent(event.confidence)}</strong></div>
          <div className={match?.found ? 'match-box' : 'match-box match-box-none'}>
            <strong>Possible match:</strong> {match ? match.text : 'Looking…'}
          </div>

          {decided ? (
            <div className="decided-note">Already decided: <strong>{review.final_decision}</strong>{review.notes ? ` · ${review.notes}` : ''}</div>
          ) : (
            <>
              <label className="field">
                <span>Note</span>
                <textarea className="textarea-input" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} placeholder={isInspect ? 'What you checked on the car.' : 'Why you decided, for example: plate dirty; matched by permit sticker.'} />
              </label>
              {saveError && <p className="form-error" role="alert">{saveError}</p>}
              <div className="decision-buttons">
                <button type="button" className="allow-button" onClick={() => decide('allow')} disabled={saving || Boolean(toast)}>Allow</button>
                <button type="button" className="deny-button" onClick={() => decide('deny')} disabled={saving || Boolean(toast)}>Deny</button>
              </div>
            </>
          )}
        </article>
      </div>
    </>
  )
}
