import Forecast from '../components/Forecast.jsx'
import { useCallback, useEffect, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { formatClock } from '../lib/format.js'
import { ErrorBanner, RefreshIcon } from '../components/ui.jsx'

function sinceText(date, now) {
  if (!date) return 'Not loaded yet'
  const minutes = Math.floor((now - date) / 60000)
  if (minutes < 1) return 'Updated just now'
  if (minutes === 1) return 'Updated 1 minute ago'
  if (minutes < 60) return `Updated ${minutes} minutes ago`
  return `Updated at ${formatClock(date)}`
}

// Screen 3: availability for drivers on a phone. No sign-in; it reads only lot
// names and counts through the public lot_availability() function.
export default function Driver() {
  const [lots, setLots] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState(null)
  const [now, setNow] = useState(() => new Date())

  const load = useCallback(async () => {
    setLoading(true)
    const { data, error: rpcError } = await supabase.rpc('lot_availability')
    if (rpcError) setError(rpcError.message)
    else { setError(''); setLots(data ?? []); setUpdated(new Date()) }
    setLoading(false)
  }, [])

  useEffect(() => { load() }, [load])
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30000)
    return () => clearInterval(timer)
  }, [])

  const withFree = lots.map((lot) => ({ ...lot, free: Math.max(0, lot.capacity - lot.occupied_count) }))
  const best = Math.max(0, ...withFree.map((lot) => lot.free))
  const recommended = best > 0 ? withFree.filter((lot) => lot.free === best) : []
  const names = recommended.map((lot) => lot.name).join(' or ')

  return (
    <main className="driver-page">
      <div className="driver-shell">
        <div className="driver-top">
          <span className="wordmark"><span className="brand-mark small-mark" aria-hidden="true">P</span><span>Campus<span className="wordmark-light">Parking</span></span></span>
          <time>{formatClock(now)}</time>
        </div>

        <p className="eyebrow">WHERE TO PARK NOW</p>
        {loading && !lots.length ? (
          <div className="empty-state"><span className="spinner" />Loading free spaces…</div>
        ) : error && !lots.length ? (
          <ErrorBanner title="Couldn’t load parking lots." onRetry={load} />
        ) : !lots.length ? (
          <div className="empty-state">No parking lots are open right now.</div>
        ) : (
          <>
            <h1 className="driver-headline">{recommended.length ? `Go to ${names}` : 'No free spaces'}</h1>
            <p className="muted">{recommended.length > 1 ? 'They have the same number of free spaces.' : recommended.length ? 'It has the most free spaces.' : 'Every lot is full. Try again in a few minutes.'}</p>

            {recommended.length > 0 ? (
              <div className="driver-recommended">
                <small>RECOMMENDED</small>
                <strong>{names}</strong>
                <span>{best} of {recommended[0].capacity} spaces free</span>
              </div>
            ) : (
              <div className="driver-recommended driver-none">
                <small>ALL LOTS FULL</small>
                <strong>No free spaces</strong>
              </div>
            )}

            <div className="driver-lots">
              {withFree.map((lot) => {
                const low = lot.free <= Math.ceil(lot.capacity * 0.15)
                const width = lot.capacity > 0 ? Math.min(100, (lot.occupied_count / lot.capacity) * 100) : 0
                return (
                  <div className="driver-lot" key={lot.name}>
                    <div className="driver-lot-head"><span>{lot.name}</span><span className={low ? 'driver-free-low' : 'driver-free'}>{lot.free} free</span></div>
                    <div className="driver-track" role="progressbar" aria-label={`${lot.name} occupancy`} aria-valuemin="0" aria-valuemax={lot.capacity} aria-valuenow={lot.occupied_count}><span className={low ? 'driver-track-low' : ''} style={{ width: `${width}%` }} /></div>
                  </div>
                )
              })}
            </div>
            {error && <ErrorBanner title="Couldn’t refresh. Showing the last counts." onRetry={load} />}
          </>
        )}

        <div style={{ marginTop: 18 }}><Forecast hours={6} compact /></div>

        <button type="button" className="refresh-button driver-refresh" onClick={load} disabled={loading}><RefreshIcon />{loading ? 'Refreshing…' : 'Refresh'}</button>
        <p className="driver-updated">{sinceText(updated, now)}</p>
        <p className="driver-updated"><a className="driver-link" href="#/signin">Staff sign in</a></p>
      </div>
    </main>
  )
}
