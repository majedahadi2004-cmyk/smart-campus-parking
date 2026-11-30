import { useCallback, useEffect, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { roleLabel } from '../lib/format.js'
import { EmptyState, ErrorBanner, FormField, LoadingState, PageHeader, focusFirstError } from '../components/ui.jsx'

const ROLES = ['admin', 'security', 'staff']
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

function AddStaffPanel({ onSaved, onClose }) {
  const [userId, setUserId] = useState('')
  const [name, setName] = useState('')
  const [role, setRole] = useState('security')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  async function submit(event) {
    event.preventDefault()
    const id = userId.trim()
    const errors = {}
    if (!id) errors['staff-user-id'] = 'Paste the user’s ID from the Supabase Users list.'
    else if (!UUID.test(id)) errors['staff-user-id'] = 'This is not a user ID. It looks like 8-4-4-4-12 letters and digits.'
    if (!name.trim()) errors['staff-name'] = 'Enter the name to show in the app.'
    setFieldErrors(errors)
    setError('')
    if (Object.keys(errors).length) return focusFirstError(errors, ['staff-user-id', 'staff-name'])
    setBusy(true)
    const { error: insertError } = await supabase.from('profiles').insert({ user_id: id, display_name: name.trim(), role, is_active: true })
    setBusy(false)
    if (!insertError) return onSaved()
    if (insertError.code === '23503') setError('No login with this ID exists yet. Create or invite the user in Supabase first.')
    else if (insertError.code === '23505') setError('This user already has a staff profile.')
    else setError(insertError.message)
  }

  return (
    <section className="card panel">
      <h2>Add staff</h2>
      <div className="notice-inline notice-inline-info">
        A new login can only be created with Supabase’s secret key, which must never be in the browser. For now, add a staff member in two parts:
        <ol className="steps-list">
          <li>In the Supabase dashboard, open <strong>Authentication → Users → Add user → Send invitation</strong> and enter their email. They get an email to set a password.</li>
          <li>Copy the new user’s <strong>User UID</strong> from that list and paste it below with their name and role.</li>
        </ol>
        A one-step invite form needs a Supabase Edge Function or the planned FastAPI service.
      </div>
      <form onSubmit={submit} noValidate aria-label="Add staff profile">
        <div className="form-grid">
          <FormField id="staff-user-id" label="User ID" error={fieldErrors['staff-user-id']}>
            <input className="text-input" value={userId} onChange={(e) => setUserId(e.target.value)} placeholder="00000000-0000-0000-0000-000000000000" autoComplete="off" />
          </FormField>
          <FormField id="staff-name" label="Name" hint="Up to 120 characters." error={fieldErrors['staff-name']}>
            <input className="text-input" value={name} onChange={(e) => setName(e.target.value)} maxLength={120} placeholder="Test Officer" />
          </FormField>
          <FormField id="staff-role" label="Role">
            <select className="select-input" value={role} onChange={(e) => setRole(e.target.value)}>{ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}</select>
          </FormField>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="form-actions">
          <button type="button" className="quiet-button" onClick={onClose}>Close</button>
          <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Saving…' : 'Add profile'}</button>
        </div>
      </form>
    </section>
  )
}

export default function Staff({ user }) {
  const [profiles, setProfiles] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [rowError, setRowError] = useState('')
  const [busyId, setBusyId] = useState(null)
  const [adding, setAdding] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    const { data, error: queryError } = await supabase.from('profiles').select('user_id, display_name, role, is_active').order('display_name')
    if (queryError) setError(queryError.message)
    else { setError(''); setProfiles(data ?? []) }
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])

  async function update(profile, changes) {
    if (profile.user_id === user.id) return
    setBusyId(profile.user_id)
    setRowError('')
    const { error: updateError } = await supabase.from('profiles').update(changes).eq('user_id', profile.user_id)
    setBusyId(null)
    if (updateError) setRowError(updateError.message)
    else load()
  }

  return (
    <>
      <PageHeader eyebrow="ADMINISTRATION" title="Staff accounts" subtitle="Who can use the app, their role, and whether their access is active.">
        {!adding && <button type="button" className="primary-button" style={{ margin: 0, padding: '0 16px', height: 40 }} onClick={() => setAdding(true)}>Add staff</button>}
      </PageHeader>
      {adding && <AddStaffPanel onClose={() => setAdding(false)} onSaved={() => { setAdding(false); load() }} />}
      {error && <ErrorBanner title="Couldn’t load staff accounts." detail={error} onRetry={load} />}
      {rowError && <ErrorBanner title="Couldn’t save the change." detail={rowError} />}
      <div className="table-card">
        {loading && !profiles.length ? (
          <LoadingState>Loading staff…</LoadingState>
        ) : !error && profiles.length === 0 ? (
          <EmptyState>No staff profiles yet.</EmptyState>
        ) : (
          <table className="data-table">
            <thead><tr><th>Name</th><th>User ID</th><th>Role</th><th>Access</th><th aria-label="Actions" /></tr></thead>
            <tbody>
              {profiles.map((profile) => {
                const self = profile.user_id === user.id
                return (
                  <tr key={profile.user_id}>
                    <td data-label="Name"><strong>{profile.display_name}</strong>{self && <span className="cell-muted"> (you)</span>}</td>
                    <td data-label="User ID" className="cell-muted" title={profile.user_id}>{profile.user_id.slice(0, 8)}…</td>
                    <td data-label="Role">
                      <select className="select-input" aria-label={`Role for ${profile.display_name}`} value={profile.role} disabled={self || busyId === profile.user_id} onChange={(e) => update(profile, { role: e.target.value })} title={self ? 'You cannot change your own role.' : undefined}>
                        {ROLES.map((item) => <option key={item} value={item}>{roleLabel(item)}</option>)}
                      </select>
                    </td>
                    <td data-label="Access"><span className={`status-tag ${profile.is_active ? 'status-tag-active' : 'status-tag-inactive'}`}>{profile.is_active ? 'Active' : 'Inactive'}</span></td>
                    <td className="cell-right">
                      {self
                        ? <span className="cell-muted">You can’t remove your own access</span>
                        : <button type="button" className="secondary-button small-button" disabled={busyId === profile.user_id} onClick={() => update(profile, { is_active: !profile.is_active })}>{profile.is_active ? 'Set inactive' : 'Set active'}</button>}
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
