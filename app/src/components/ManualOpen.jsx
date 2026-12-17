import { useState } from 'react'
import { api } from '../lib/api.js'
import { normalizePlate } from '../lib/format.js'
import { ErrorBanner, FormField, SuccessLine } from './ui.jsx'

// Security and admins open the barrier by hand (a misread plate never locks
// anyone out). Saved in Activity as an allow with the officer's name and reason.
export default function ManualOpen() {
  const [reason, setReason] = useState('')
  const [plate, setPlate] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [done, setDone] = useState('')

  async function open(event) {
    event.preventDefault()
    if (reason.trim().length < 3) return setFieldError('Say why the barrier is opened, for example “Plate card damaged”.')
    setBusy(true); setError(''); setDone('')
    try {
      await api('/gate/manual-open', { method: 'POST', body: { reason: reason.trim(), plate_number: normalizePlate(plate) || null } })
      setDone('Barrier opened. Saved in Activity.')
      setReason(''); setPlate('')
    } catch (err) {
      setError(err.message)
    }
    setBusy(false)
  }

  return (
    <form className="card panel" onSubmit={open} noValidate aria-labelledby="manual-open-title">
      <h2 id="manual-open-title">Open the barrier by hand</h2>
      <p className="muted" style={{ marginBottom: 12 }}>For a driver the camera could not clear, such as a damaged plate. Your name and the reason are saved.</p>
      <div className="form-grid">
        <FormField id="manual-reason" label="Reason" error={fieldError}>
          <input className="text-input" value={reason} maxLength={200} onChange={(e) => { setReason(e.target.value); setFieldError('') }} placeholder="Plate card damaged" autoComplete="off" />
        </FormField>
        <FormField id="manual-plate" label="Plate (optional)">
          <input className="text-input" value={plate} maxLength={32} onChange={(e) => setPlate(e.target.value)} placeholder="TST-1274" autoComplete="off" />
        </FormField>
        <div className="field-button"><button type="submit" className="primary-button" style={{ margin: 0, padding: '0 16px', height: 40 }} disabled={busy}>{busy ? 'Opening…' : 'Open barrier'}</button></div>
      </div>
      {done && <SuccessLine style={{ marginTop: 10 }}>{done}</SuccessLine>}
      {error && <ErrorBanner title="The barrier was not opened." detail={error} />}
    </form>
  )
}
