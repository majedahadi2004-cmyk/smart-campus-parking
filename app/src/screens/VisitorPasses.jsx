import { useCallback, useEffect, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { PLATE_PATTERN, formatDateTime, normalizePlate, one, toDateTimeInput } from '../lib/format.js'
import { EmptyState, ErrorBanner, FormField, LoadingState, PageHeader, PlateBox, SuccessLine, focusFirstError } from '../components/ui.jsx'

function passState(pass, now = new Date()) {
  if (new Date(pass.valid_until) < now) return 'expired'
  if (new Date(pass.valid_from) > now) return 'upcoming'
  return 'active'
}
const STATE_LABEL = { active: 'Active', upcoming: 'Upcoming', expired: 'Expired' }

function hostName(pass, user) {
  if (pass.host_id === user.id) return 'You'
  return one(pass.profiles)?.display_name || 'Another staff member'
}

function NewPassForm({ user, onSaved, onClose }) {
  const start = new Date()
  start.setSeconds(0, 0)
  const end = new Date(start.getTime() + 4 * 60 * 60 * 1000)
  const [plate, setPlate] = useState('')
  const [from, setFrom] = useState(toDateTimeInput(start))
  const [until, setUntil] = useState(toDateTimeInput(end))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [existing, setExisting] = useState(null)

  function validate(cleanPlate) {
    const errors = {}
    if (!cleanPlate) errors['pass-plate'] = 'Enter the visitor’s plate number, for example TST-9001.'
    else if (!PLATE_PATTERN.test(cleanPlate)) errors['pass-plate'] = 'Use 2 to 16 letters, digits, spaces or dashes.'
    if (!from) errors['pass-from'] = 'Enter when the pass starts.'
    if (!until) errors['pass-until'] = 'Enter when the pass ends.'
    else if (from && new Date(until) <= new Date(from)) errors['pass-until'] = 'The end time must be after the start time.'
    return errors
  }

  async function submit(event) {
    event.preventDefault()
    const cleanPlate = normalizePlate(plate)
    const errors = validate(cleanPlate)
    setFieldErrors(errors)
    setError('')
    if (Object.keys(errors).length) return focusFirstError(errors, ['pass-plate', 'pass-from', 'pass-until'])
    setBusy(true)
    // UC-08 5b: a plate that already has a current pass gets an Extend offer instead.
    const { data: current, error: findError } = await supabase
      .from('visitor_passes')
      .select('id, plate_number, valid_from, valid_until, host_id')
      .eq('plate_number', cleanPlate)
      .gte('valid_until', new Date().toISOString())
      .order('valid_until', { ascending: false })
      .limit(1)
    if (findError) { setBusy(false); return setError(findError.message) }
    if (current?.length) {
      setBusy(false)
      return setExisting(current[0])
    }
    const { error: insertError } = await supabase.from('visitor_passes').insert({
      plate_number: cleanPlate,
      valid_from: new Date(from).toISOString(),
      valid_until: new Date(until).toISOString(),
      host_id: user.id,
    })
    setBusy(false)
    if (insertError) setError(insertError.message)
    else onSaved(`Visitor pass for ${cleanPlate} saved.`)
  }

  async function extend() {
    const newEnd = new Date(until)
    if (newEnd <= new Date(existing.valid_until)) return setError('Choose an end time later than the current pass ends to extend it.')
    setBusy(true)
    setError('')
    const { error: updateError } = await supabase.from('visitor_passes').update({ valid_until: newEnd.toISOString() }).eq('id', existing.id)
    setBusy(false)
    if (updateError) setError(updateError.message)
    else onSaved(`Pass for ${existing.plate_number} extended to ${formatDateTime(newEnd)}.`)
  }

  return (
    <form className="card panel" onSubmit={submit} noValidate aria-labelledby="new-pass-title">
      <h2 id="new-pass-title">New visitor pass</h2>
      <p className="muted" style={{ marginBottom: 12 }}>You are recorded as the host. The gate allows this plate between the two times. All fields are required.</p>
      <div className="form-grid">
        <FormField id="pass-plate" label="Plate number" hint="Letters are made capital automatically." error={fieldErrors['pass-plate']}>
          <input className="text-input" value={plate} onChange={(e) => { setPlate(e.target.value); setExisting(null) }} maxLength={32} placeholder="TST-9001" autoComplete="off" autoFocus required />
        </FormField>
        <FormField id="pass-from" label="Starts" error={fieldErrors['pass-from']}>
          <input className="text-input" type="datetime-local" value={from} onChange={(e) => setFrom(e.target.value)} required />
        </FormField>
        <FormField id="pass-until" label="Ends" hint="Default: 4 hours after the start." error={fieldErrors['pass-until']}>
          <input className="text-input" type="datetime-local" value={until} onChange={(e) => setUntil(e.target.value)} required />
        </FormField>
      </div>
      {existing && (
        <div className="notice-inline" style={{ marginTop: 14 }}>
          <strong>{existing.plate_number}</strong> already has an {passState(existing)} pass from {formatDateTime(existing.valid_from)} to {formatDateTime(existing.valid_until)}. Extend it to the end time above instead of making a second pass?
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="button" className="quiet-button" onClick={onClose}>Cancel</button>
        {existing
          ? <button type="button" className="primary-button" onClick={extend} disabled={busy}>{busy ? 'Saving…' : `Extend to ${formatDateTime(until)}`}</button>
          : <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Saving…' : 'Save pass'}</button>}
      </div>
    </form>
  )
}

export default function VisitorPasses({ user }) {
  const [filter, setFilter] = useState('active')
  const [passes, setPasses] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    const now = new Date().toISOString()
    let query = supabase
      .from('visitor_passes')
      .select('id, plate_number, valid_from, valid_until, host_id, profiles(display_name)')
      .order('valid_from', { ascending: false })
      .limit(200)
    if (filter === 'active') query = query.lte('valid_from', now).gte('valid_until', now)
    const { data, error: queryError } = await query
    if (queryError) setError(queryError.message)
    else { setError(''); setPasses(data ?? []) }
    setLoading(false)
  }, [filter])

  useEffect(() => { load() }, [load])

  return (
    <>
      <PageHeader eyebrow="VISITORS" title="Visitor passes" subtitle="Short passes that let a visitor’s plate through the gate.">
        <div className="filter-row" role="group" aria-label="Filter passes">
          {[['active', 'Active'], ['all', 'All']].map(([id, label]) => (
            <button key={id} type="button" className={filter === id ? 'filter-chip filter-chip-active' : 'filter-chip'} aria-pressed={filter === id} onClick={() => setFilter(id)}>{label}</button>
          ))}
          {!adding && <button type="button" className="primary-button" style={{ margin: 0, padding: '0 16px', height: 38 }} onClick={() => { setAdding(true); setNotice('') }}>New pass</button>}
        </div>
      </PageHeader>

      {adding && <NewPassForm user={user} onClose={() => setAdding(false)} onSaved={(message) => { setAdding(false); setNotice(message); load() }} />}
      {notice && <SuccessLine style={{ marginBottom: 14 }}>{notice}</SuccessLine>}
      {error && <ErrorBanner title="Couldn’t load visitor passes." detail={error} onRetry={load} />}
      <div className="table-card">
        {loading && !passes.length ? (
          <LoadingState>Loading visitor passes…</LoadingState>
        ) : !error && passes.length === 0 ? (
          <EmptyState>{filter === 'active' ? 'No visitor passes are active right now.' : 'No visitor passes have been issued yet.'}</EmptyState>
        ) : (
          <table className="data-table">
            <thead><tr><th>Status</th><th>Plate</th><th>Starts</th><th>Ends</th><th>Host</th></tr></thead>
            <tbody>
              {passes.map((pass) => {
                const state = passState(pass)
                return (
                  <tr key={pass.id}>
                    <td data-label="Status"><span className={`status-tag status-tag-${state}`}>{STATE_LABEL[state]}</span></td>
                    <td data-label="Plate"><PlateBox plate={pass.plate_number} /></td>
                    <td data-label="Starts" className="cell-nowrap">{formatDateTime(pass.valid_from)}</td>
                    <td data-label="Ends" className="cell-nowrap">{formatDateTime(pass.valid_until)}</td>
                    <td data-label="Host">{hostName(pass, user)}</td>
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
