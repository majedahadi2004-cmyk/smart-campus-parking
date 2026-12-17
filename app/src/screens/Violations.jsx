import { useCallback, useEffect, useState } from 'react'
import { API_URL, api } from '../lib/api.js'
import { formatDateTime, normalizePlate } from '../lib/format.js'
import { photoLinks } from '../lib/gateChecks.js'
import { supabase } from '../supabaseClient.js'
import { EmptyState, ErrorBanner, FormField, LoadingState, PageHeader, PlateBox, RefreshButton, SuccessLine, focusFirstError } from '../components/ui.jsx'

const TYPES = {
  no_permit: 'No permit',
  wrong_lot: 'Wrong lot',
  outside_hours: 'Outside permitted hours',
  blocking: 'Blocking a space or lane',
  other: 'Other',
}

// The photo goes up after the report is saved (raw body, like the camera photos).
async function uploadPhoto(violationId, file) {
  const { data } = await supabase.auth.getSession()
  const response = await fetch(`${API_URL}/api/violations/${violationId}/photo`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${data.session?.access_token}`, 'Content-Type': file.type || 'image/jpeg' },
    body: file,
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(payload?.error?.message || payload?.detail || `The photo was not saved (HTTP ${response.status}).`)
  }
}

export default function Violations({ lots = [] }) {
  const [rows, setRows] = useState([])
  const [links, setLinks] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [plate, setPlate] = useState('')
  const [type, setType] = useState('wrong_lot')
  const [lotId, setLotId] = useState('')
  const [note, setNote] = useState('')
  const [photo, setPhoto] = useState(null)
  const [fieldError, setFieldError] = useState('')
  const [busy, setBusy] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api('/violations')
      setRows(data)
      setLinks(await photoLinks(data.map((row) => row.photo_path)))
      setError('')
    } catch (err) {
      setError(err.message)
    }
    setLoading(false)
  }, [])
  useEffect(() => { load() }, [load])

  async function submit(event) {
    event.preventDefault()
    const clean = normalizePlate(plate)
    if (!clean) { setFieldError('Enter the plate, for example TST-1274.'); return focusFirstError({ 'violation-plate': true }, ['violation-plate']) }
    setBusy(true); setSaveError(''); setNotice('')
    try {
      const row = await api('/violations', { method: 'POST', body: { plate_number: clean, violation_type: type, lot_id: lotId || null, note: note.trim() || null } })
      if (photo) {
        try { await uploadPhoto(row.id, photo) } catch (err) { setSaveError(`Report saved, but the photo was not: ${err.message}`) }
      }
      setNotice(`Violation for ${row.plate_number} saved.`)
      setPlate(''); setNote(''); setPhoto(null); event.target.reset()
      load()
    } catch (err) {
      setSaveError(err.message)
    }
    setBusy(false)
  }

  return (
    <>
      <PageHeader eyebrow="SECURITY" title="Violations" subtitle="Record a parking violation with a photo. Photos are deleted after 30 days.">
        <RefreshButton onClick={load} busy={loading} />
      </PageHeader>

      <form className="card panel" onSubmit={submit} noValidate aria-labelledby="new-violation-title">
        <h2 id="new-violation-title">Report a violation</h2>
        <div className="form-grid">
          <FormField id="violation-plate" label="Plate number" error={fieldError}>
            <input className="text-input" value={plate} maxLength={32} onChange={(e) => { setPlate(e.target.value); setFieldError('') }} placeholder="TST-1274" autoComplete="off" />
          </FormField>
          <FormField id="violation-type" label="Type">
            <select className="text-input" value={type} onChange={(e) => setType(e.target.value)}>
              {Object.entries(TYPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </FormField>
          <FormField id="violation-lot" label="Lot">
            <select className="text-input" value={lotId} onChange={(e) => setLotId(e.target.value)}>
              <option value="">Not in a lot</option>
              {lots.map((lot) => <option key={lot.id} value={lot.id}>{lot.name}</option>)}
            </select>
          </FormField>
          <FormField id="violation-note" label="Note (optional)">
            <input className="text-input" value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="Parked across two bays" autoComplete="off" />
          </FormField>
          <FormField id="violation-photo" label="Photo (optional)" hint="The car and plate only, no people.">
            <input className="text-input" type="file" accept="image/jpeg,image/png" capture="environment" onChange={(e) => setPhoto(e.target.files?.[0] || null)} />
          </FormField>
          <div className="field-button"><button type="submit" className="primary-button" style={{ margin: 0, padding: '0 16px', height: 40 }} disabled={busy}>{busy ? 'Saving…' : 'Save violation'}</button></div>
        </div>
        {notice && <SuccessLine style={{ marginTop: 10 }}>{notice}</SuccessLine>}
        {saveError && <ErrorBanner title="Not everything was saved." detail={saveError} />}
      </form>

      {error && <ErrorBanner title="Couldn’t load violations." detail={error} onRetry={load} />}
      {loading && !rows.length ? <LoadingState>Loading violations…</LoadingState>
        : !error && rows.length === 0 ? <EmptyState>No violations have been reported.</EmptyState>
        : rows.length > 0 && (
          <section className="card panel" aria-label="Reported violations">
            <table className="data-table">
              <thead><tr><th>When</th><th>Plate</th><th>Type</th><th>Lot</th><th>Note</th><th>Reported by</th><th>Photo</th></tr></thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td>{formatDateTime(row.occurred_at)}</td>
                    <td><PlateBox plate={row.plate_number} /></td>
                    <td>{TYPES[row.violation_type] || row.violation_type}</td>
                    <td>{row.parking_lots?.name || '–'}</td>
                    <td>{row.note || '–'}</td>
                    <td>{row.profiles?.display_name || '–'}</td>
                    <td>{links[row.photo_path] ? <a href={links[row.photo_path]} target="_blank" rel="noreferrer">View</a> : '–'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        )}
    </>
  )
}
