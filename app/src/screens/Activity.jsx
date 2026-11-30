import { useCallback, useEffect, useRef, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { cleanReason, firstName, formatClock, formatDateTime, one, todayLocal } from '../lib/format.js'
import { DECISIONS, DecisionTag, EmptyState, ErrorBanner, LoadingState, PageHeader, PlateBox } from '../components/ui.jsx'

const PAGE_SIZE = 50
const DECISION_FILTERS = ['all', ...DECISIONS]

// Start and end of the chosen period, using the browser's own day boundaries.
function periodRange(period, day) {
  const startOfToday = new Date()
  startOfToday.setHours(0, 0, 0, 0)
  const addDays = (date, n) => { const next = new Date(date); next.setDate(next.getDate() + n); return next }
  switch (period) {
    case 'yesterday': return { from: addDays(startOfToday, -1), to: startOfToday }
    case 'week': return { from: addDays(startOfToday, -6), to: addDays(startOfToday, 1) }
    case 'all': return { from: new Date(2000, 0, 1), to: addDays(startOfToday, 1) }
    case 'day': {
      const [y, m, d] = day.split('-').map(Number)
      const start = new Date(y, m - 1, d)
      return { from: start, to: addDays(start, 1) }
    }
    default: return { from: startOfToday, to: addDays(startOfToday, 1) }
  }
}

// "Plate unclear → allowed by Rana" for decided reviews.
function reasonWithOutcome(event) {
  const reason = cleanReason(event.decision_reason)
  if (event.decision !== 'review' && event.decision !== 'inspect') return reason
  const review = one(event.security_reviews)
  if (!review) return reason
  if (!review.final_decision) return `${reason} → waiting for security`
  const by = firstName(one(review.profiles)?.display_name)
  return `${reason} → ${review.final_decision === 'allow' ? 'allowed' : 'denied'}${by ? ` by ${by}` : ''}`
}

export default function Activity() {
  const [decision, setDecision] = useState('all')
  const [period, setPeriod] = useState('today')
  const [day, setDay] = useState(todayLocal())
  const [limit, setLimit] = useState(PAGE_SIZE)
  const [events, setEvents] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const requestId = useRef(0)

  const load = useCallback(async (silent = false) => {
    const id = ++requestId.current
    if (!silent) setLoading(true)
    const { from, to } = periodRange(period, day)
    let query = supabase
      .from('gate_events')
      .select('id, occurred_at, decision, plate_number, decision_reason, parking_lots(name), security_reviews(final_decision, profiles(display_name))', { count: 'exact' })
      .gte('occurred_at', from.toISOString())
      .lt('occurred_at', to.toISOString())
      .order('occurred_at', { ascending: false })
      .range(0, limit - 1)
    if (decision !== 'all') query = query.eq('decision', decision)
    const { data, error: queryError, count } = await query
    if (id !== requestId.current) return // a newer filter has started loading
    if (queryError) {
      if (!silent) setError(queryError.message)
    } else {
      setError('')
      setEvents(data ?? [])
      setTotal(count ?? 0)
    }
    if (!silent) setLoading(false)
  }, [decision, period, day, limit])

  useEffect(() => { load() }, [load])
  // Quiet refresh every six seconds keeps the filter, the rows loaded and the scroll position.
  useEffect(() => {
    const timer = window.setInterval(() => load(true), 6000)
    return () => window.clearInterval(timer)
  }, [load])

  function chooseDecision(next) { setDecision(next); setLimit(PAGE_SIZE) }
  function choosePeriod(next) { setPeriod(next); setLimit(PAGE_SIZE) }
  const multiDay = period === 'week' || period === 'all'

  return (
    <>
      <PageHeader eyebrow="GATE ACTIVITY" title="Recent gate decisions" subtitle="Saved gate checks · refreshes every few seconds">
        <div className="filter-row" role="group" aria-label="Filter by decision">
          {DECISION_FILTERS.map((item) => (
            <button key={item} type="button" className={decision === item ? 'filter-chip filter-chip-active' : 'filter-chip'} aria-pressed={decision === item} onClick={() => chooseDecision(item)}>
              {item === 'all' ? 'All' : item[0].toUpperCase() + item.slice(1)}
            </button>
          ))}
          <select className="select-input" aria-label="Date" value={period} onChange={(e) => choosePeriod(e.target.value)}>
            <option value="today">Today</option>
            <option value="yesterday">Yesterday</option>
            <option value="week">Last 7 days</option>
            <option value="all">All time</option>
            <option value="day">Choose a day…</option>
          </select>
          {period === 'day' && <input className="text-input" type="date" aria-label="Day" value={day} max={todayLocal()} onChange={(e) => { if (e.target.value) { setDay(e.target.value); setLimit(PAGE_SIZE) } }} />}
        </div>
      </PageHeader>

      {error && <ErrorBanner title="Couldn’t load gate decisions." detail={error} onRetry={() => load()} />}
      <div className="table-card">
        {loading && !events.length ? (
          <LoadingState>Loading gate decisions…</LoadingState>
        ) : !error && events.length === 0 ? (
          <EmptyState>{period === 'all' && decision === 'all' ? 'No gate decisions have been recorded yet.' : 'No gate decisions in this period. Choose “All time” or another day to see older ones.'}</EmptyState>
        ) : (
          <>
            <table className="data-table">
              <thead><tr><th>Time</th><th>Decision</th><th>Plate</th><th>Reason</th><th>Lot</th></tr></thead>
              <tbody>
                {events.map((event) => (
                  <tr key={event.id}>
                    <td data-label="Time" className="cell-nowrap">{multiDay ? formatDateTime(event.occurred_at) : formatClock(event.occurred_at)}</td>
                    <td data-label="Decision"><DecisionTag decision={event.decision} /></td>
                    <td data-label="Plate"><PlateBox plate={event.plate_number} /></td>
                    <td data-label="Reason">{reasonWithOutcome(event)}</td>
                    <td data-label="Lot" className="cell-nowrap">{one(event.parking_lots)?.name || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="table-footer">
              {events.length < total
                ? <button type="button" className="secondary-button" onClick={() => setLimit((n) => n + PAGE_SIZE)} disabled={loading}>Load more ({total - events.length} left)</button>
                : <span className="cell-muted">{total} {total === 1 ? 'decision' : 'decisions'}</span>}
            </div>
          </>
        )}
      </div>
    </>
  )
}
