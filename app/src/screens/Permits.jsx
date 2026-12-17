import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api.js'
import { supabase } from '../supabaseClient.js'
import { PLATE_PATTERN, formatDateOnly, formatDay, normalizePlate, todayLocal } from '../lib/format.js'
import { EmptyState, ErrorBanner, FormField, LoadingState, PageHeader, PlateBox, SuccessLine, focusFirstError } from '../components/ui.jsx'

const PERMIT_TYPES = ['student', 'faculty', 'staff']

// What to show for a permit: a permit whose end date has passed is "Expired",
// whatever its stored status.
function permitState(permit) {
  if (permit.valid_until < todayLocal()) return 'expired'
  return permit.status
}

const STATE_LABEL = { active: 'Active', suspended: 'Suspended', revoked: 'Cancelled', expired: 'Expired' }

function AddPermitForm({ vehicle, onSaved, onCancel }) {
  const today = todayLocal()
  const nextYear = `${Number(today.slice(0, 4)) + 1}${today.slice(4)}`
  const [type, setType] = useState('student')
  const [from, setFrom] = useState(today)
  const [until, setUntil] = useState(nextYear)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const ids = { from: `permit-from-${vehicle.id}`, until: `permit-until-${vehicle.id}` }

  async function submit(event) {
    event.preventDefault()
    const errors = {}
    if (!from) errors[ids.from] = 'Enter the first day of the permit.'
    if (!until) errors[ids.until] = 'Enter the last day of the permit.'
    else if (from && until < from) errors[ids.until] = 'The end date must be on or after the start date.'
    setFieldErrors(errors)
    setError('')
    if (Object.keys(errors).length) return focusFirstError(errors, [ids.from, ids.until])
    setBusy(true)
    try {
      await api(`/vehicles/${vehicle.id}/permits`, { method: 'POST', body: { permit_type: type, valid_from: from, valid_until: until } })
      onSaved()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="inline-form" onSubmit={submit} noValidate aria-label={`Add permit for ${vehicle.plate_number}`}>
      <div className="form-grid">
        <FormField id={`permit-type-${vehicle.id}`} label="Permit type">
          <select className="select-input" value={type} onChange={(e) => setType(e.target.value)} autoFocus>
            {PERMIT_TYPES.map((item) => <option key={item} value={item}>{item[0].toUpperCase() + item.slice(1)}</option>)}
          </select>
        </FormField>
        <FormField id={ids.from} label="Valid from" error={fieldErrors[ids.from]}>
          <input className="text-input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} required />
        </FormField>
        <FormField id={ids.until} label="Valid until" hint="Default: one year." error={fieldErrors[ids.until]}>
          <input className="text-input" type="date" value={until} onChange={(e) => setUntil(e.target.value)} required />
        </FormField>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="form-actions">
        <button type="button" className="quiet-button" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Saving…' : 'Save permit'}</button>
      </div>
    </form>
  )
}

function VehicleBlock({ vehicle, highlight, onChanged }) {
  const [adding, setAdding] = useState(false)
  const [confirmingId, setConfirmingId] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const permits = [...(vehicle.vehicle_permits || [])].sort((a, b) => (a.valid_from < b.valid_from ? 1 : -1))

  async function setStatus(permit, status) {
    setBusyId(permit.id)
    setError('')
    try {
      await api(`/permits/${permit.id}`, { method: 'PATCH', body: { status } })
      onChanged()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusyId(null)
      setConfirmingId(null)
    }
  }

  return (
    <article className={`table-card vehicle-block${highlight ? ' vehicle-highlight' : ''}`}>
      <div className="vehicle-head">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <PlateBox plate={vehicle.plate_number} />
          <span className="muted">Registered {formatDay(vehicle.created_at)} · {permits.length} {permits.length === 1 ? 'permit' : 'permits'}</span>
        </div>
        {!adding && <button type="button" className="secondary-button small-button" onClick={() => setAdding(true)}>Add permit</button>}
      </div>
      {error && <div style={{ padding: '10px 16px 0' }}><ErrorBanner title="Couldn’t change the permit." detail={error} /></div>}
      {permits.length > 0 && (
        <table className="data-table">
          <thead><tr><th>Type</th><th>Status</th><th>Valid from</th><th>Valid until</th><th aria-label="Actions" /></tr></thead>
          <tbody>
            {permits.map((permit) => {
              const state = permitState(permit)
              return (
                <tr key={permit.id}>
                  <td data-label="Type" style={{ textTransform: 'capitalize' }}>{permit.permit_type}</td>
                  <td data-label="Status"><span className={`status-tag status-tag-${state === 'revoked' ? 'revoked' : state}`}>{STATE_LABEL[state]}</span></td>
                  <td data-label="Valid from" className="cell-nowrap">{formatDateOnly(permit.valid_from)}</td>
                  <td data-label="Valid until" className="cell-nowrap">{formatDateOnly(permit.valid_until)}</td>
                  <td className="cell-right">
                    {confirmingId === permit.id ? (
                      <div className="row-actions">
                        <span className="cell-muted" style={{ alignSelf: 'center' }}>Cancel this permit?</span>
                        <button type="button" className="danger-button small-button" onClick={() => setStatus(permit, 'revoked')} disabled={busyId === permit.id}>Yes, cancel</button>
                        <button type="button" className="quiet-button small-button" onClick={() => setConfirmingId(null)}>No</button>
                      </div>
                    ) : permit.status !== 'revoked' ? (
                      <div className="row-actions">
                        {permit.status === 'active'
                          ? <button type="button" className="secondary-button small-button" onClick={() => setStatus(permit, 'suspended')} disabled={busyId === permit.id}>Suspend</button>
                          : <button type="button" className="secondary-button small-button" onClick={() => setStatus(permit, 'active')} disabled={busyId === permit.id}>Reactivate</button>}
                        <button type="button" className="quiet-button small-button" onClick={() => setConfirmingId(permit.id)}>Cancel permit</button>
                      </div>
                    ) : null}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
      {adding && <AddPermitForm vehicle={vehicle} onCancel={() => setAdding(false)} onSaved={() => { setAdding(false); onChanged() }} />}
    </article>
  )
}

const hhmm = (t) => (t.startsWith('24:') ? '24:00' : t.slice(0, 5))
const TYPE_ORDER = { faculty: 0, staff: 1, student: 2 }

// Which permit type may park in which lot and when (permit_type_lots). Read only;
// the gate sends an allowed car to the open lot with the most free spaces.
function LotRules() {
  const [rules, setRules] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    supabase.from('permit_type_lots').select('permit_type, allowed_from, allowed_to, parking_lots(name)').then(({ data, error: err }) => {
      if (err) return setError(err.message)
      setRules([...data].sort((a, b) => TYPE_ORDER[a.permit_type] - TYPE_ORDER[b.permit_type] || a.parking_lots.name.localeCompare(b.parking_lots.name)))
    })
  }, [])
  return (
    <section className="card panel" aria-labelledby="lot-rules-title">
      <h2 id="lot-rules-title">Lot and hour rules</h2>
      <p className="muted" style={{ marginBottom: 12 }}>A car with a valid permit is sent to an allowed lot that is open now and has free spaces. Outside these hours, or when those lots are full, it is refused. Visitor passes may use any lot.</p>
      {error ? <ErrorBanner title="Couldn’t load the lot rules." detail={error} />
        : rules === null ? <LoadingState>Loading rules…</LoadingState>
        : rules.length === 0 ? <EmptyState>No lot rules: every permit may use every lot at any time.</EmptyState>
        : (
          <table className="data-table">
            <thead><tr><th>Permit type</th><th>Lot</th><th>Hours</th></tr></thead>
            <tbody>
              {rules.map((rule) => (
                <tr key={rule.permit_type + rule.parking_lots.name}>
                  <td style={{ textTransform: 'capitalize' }}>{rule.permit_type}</td>
                  <td>{rule.parking_lots.name}</td>
                  <td>{hhmm(rule.allowed_from) === '00:00' && hhmm(rule.allowed_to) === '24:00' ? 'All day' : `${hhmm(rule.allowed_from)}–${hhmm(rule.allowed_to)}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
    </section>
  )
}

export default function Permits() {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [vehicles, setVehicles] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [newPlate, setNewPlate] = useState('')
  const [addBusy, setAddBusy] = useState(false)
  const [addError, setAddError] = useState('')
  const [notice, setNotice] = useState('')
  const [highlight, setHighlight] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setVehicles(await api(query ? `/vehicles?plate=${encodeURIComponent(query)}` : '/vehicles'))
      setError('')
    } catch (err) {
      setError(err.message)
    }
    setLoading(false)
  }, [query])

  useEffect(() => { load() }, [load])
  // Search a short moment after typing stops.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(normalizePlate(search)), 250)
    return () => clearTimeout(timer)
  }, [search])

  async function addVehicle(event) {
    event.preventDefault()
    const plate = normalizePlate(newPlate)
    if (!plate) setAddError('Enter a plate number, for example TST-1274.')
    else if (!PLATE_PATTERN.test(plate)) setAddError('Use 2 to 16 letters, digits, spaces or dashes.')
    if (!plate || !PLATE_PATTERN.test(plate)) return focusFirstError({ 'new-plate': true }, ['new-plate'])
    setAddBusy(true)
    setAddError('')
    setNotice('')
    try {
      await api('/vehicles', { method: 'POST', body: { plate_number: plate } })
      setNotice(`${plate} added. Add its permit below.`)
    } catch (err) {
      if (err.status !== 409) { setAddBusy(false); return setAddError(err.message) }
      setNotice(`${plate} is already registered, so it is shown below.`)
    }
    setAddBusy(false)
    setNewPlate('')
    setHighlight(plate)
    setSearch(plate)
    setQuery(plate)
  }

  return (
    <>
      <PageHeader eyebrow="ADMINISTRATION" title="Parking permits" subtitle="Find a vehicle by its plate, add vehicles and permits, and suspend or cancel permits.">
        <input className="text-input" type="search" placeholder="Search plate…" aria-label="Search plate" value={search} onChange={(e) => setSearch(e.target.value)} />
      </PageHeader>

      <form className="card panel" onSubmit={addVehicle} noValidate aria-labelledby="add-vehicle-title">
        <h2 id="add-vehicle-title">Add vehicle</h2>
        <p className="muted" style={{ marginBottom: 12 }}>Register a plate first, then give it a permit.</p>
        <div className="form-grid">
          <FormField id="new-plate" label="Plate number" error={addError}>
            <input className="text-input" value={newPlate} onChange={(e) => { setNewPlate(e.target.value); setAddError('') }} maxLength={32} placeholder="TST-1274" autoComplete="off" />
          </FormField>
          <div className="field-button"><button type="submit" className="primary-button" style={{ margin: 0, padding: '0 16px', height: 40 }} disabled={addBusy}>{addBusy ? 'Checking…' : 'Add vehicle'}</button></div>
        </div>
        {notice && <SuccessLine style={{ marginTop: 10 }}>{notice}</SuccessLine>}
      </form>

      <LotRules />

      {error && <ErrorBanner title="Couldn’t load vehicles." detail={error} onRetry={load} />}
      {loading && !vehicles.length ? (
        <LoadingState>Loading vehicles…</LoadingState>
      ) : !error && vehicles.length === 0 ? (
        <EmptyState>{query ? `No vehicle matches “${query}”.` : 'No vehicles have been registered yet.'}</EmptyState>
      ) : (
        vehicles.map((vehicle) => <VehicleBlock key={vehicle.id} vehicle={vehicle} highlight={vehicle.plate_number === highlight} onChanged={load} />)
      )}
    </>
  )
}
