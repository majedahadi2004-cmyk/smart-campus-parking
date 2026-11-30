import { useCallback, useEffect, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { cleanReason, formatClock, formatDateOnly, formatDateTime, monthYear, normalizePlate, one, percent, todayLocal } from '../lib/format.js'
import { deleteGateChecks, photoLinks } from '../lib/gateChecks.js'
import { navigate } from '../lib/routes.js'
import { ConfirmBox, DecisionTag, ErrorBanner, LoadingState, Toast } from '../components/ui.jsx'

const NO_SUCH_REVIEW = '00000000-0000-0000-0000-000000000000'

// True once database/review_plate_correction.sql has been run. Calling the
// function for a review that does not exist fails inside the function when it
// is installed, and fails with "function not found" (PGRST202) when it is not.
async function hasDecideReview() {
  const { error } = await supabase.rpc('decide_review', { review_id: NO_SUCH_REVIEW, decision: 'deny', note: null, corrected_plate: null })
  return !error || error.code !== 'PGRST202'
}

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
  const [canCorrect, setCanCorrect] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [toast, setToast] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    const [{ data, error: queryError }, correctable] = await Promise.all([
      supabase
        .from('security_reviews')
        .select('id, final_decision, notes, reviewed_at, gate_events(id, plate_number, confidence, decision, decision_reason, occurred_at, photo_path, parking_lots(name))')
        .eq('id', reviewId)
        .maybeSingle(),
      hasDecideReview(),
    ])
    if (queryError) setError(queryError.message)
    else if (!data) setError('This review could not be found.')
    else {
      setError('')
      setReview(data)
      setPlate(one(data.gate_events)?.plate_number || '')
      const path = one(data.gate_events)?.photo_path
      setPhoto(path ? (await photoLinks([path]))[path] || '' : '')
    }
    setCanCorrect(correctable)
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
    const timer = setTimeout(() => navigate('reviews'), 1500)
    return () => clearTimeout(timer)
  }, [toast])

  async function decide(decision) {
    setSaving(true)
    setSaveError('')
    const event = one(review.gate_events)
    const corrected = normalizePlate(plate)
    const trimmedNote = note.trim() || null
    let saved
    if (canCorrect) {
      const { data, error: rpcError } = await supabase.rpc('decide_review', {
        review_id: review.id,
        decision,
        note: trimmedNote,
        corrected_plate: corrected && corrected !== event.plate_number ? corrected : null,
      })
      if (rpcError) {
        setSaving(false)
        return setSaveError(rpcError.message)
      }
      saved = data === true
    } else {
      // Only an open review is updated, so two officers cannot both decide it.
      const { data, error: updateError } = await supabase
        .from('security_reviews')
        .update({ final_decision: decision, notes: trimmedNote, reviewer_id: user.id, reviewed_at: new Date().toISOString() })
        .eq('id', review.id)
        .is('final_decision', null)
        .select('id')
      if (updateError) {
        setSaving(false)
        return setSaveError(updateError.message)
      }
      saved = data.length > 0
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
