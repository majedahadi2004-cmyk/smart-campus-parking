import { useEffect, useState } from 'react'
import { API_URL } from '../lib/api.js'

// Predicted free spaces per lot for the coming hours (public, counts only).
// Hidden when the gate service cannot be reached.
export default function Forecast({ hours = 8, compact = false }) {
  const [data, setData] = useState(null)

  useEffect(() => {
    let stop = false
    const load = () => fetch(`${API_URL}/forecast?hours=${hours}`)
      .then((response) => (response.ok ? response.json() : null))
      .then((body) => { if (!stop) setData(body) })
      .catch(() => { if (!stop) setData(null) })
    load()
    const timer = setInterval(load, 10 * 60 * 1000)
    return () => { stop = true; clearInterval(timer) }
  }, [hours])

  if (!data?.lots?.length) return null
  return (
    <section className={compact ? 'forecast forecast-compact' : 'card panel forecast'} aria-labelledby="forecast-title">
      <h2 id="forecast-title" style={{ fontSize: compact ? 15 : undefined }}>Forecast: free spaces in the coming hours</h2>
      {data.lots.map((lot) => (
        <div key={lot.lot} style={{ marginTop: 10 }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 4 }}>{lot.lot}</div>
          <div style={{ display: 'grid', gridTemplateColumns: `repeat(${lot.hours.length}, 1fr)`, gap: 4, alignItems: 'end' }}>
            {lot.hours.map((h) => {
              const free = Math.max(0, h.capacity - h.predicted_occupied)
              const share = h.capacity ? h.predicted_occupied / h.capacity : 0
              const label = h.hour.slice(11, 16)
              return (
                <div key={h.hour} title={`${label}: about ${free} free of ${h.capacity}`} style={{ textAlign: 'center', fontSize: 11 }}>
                  <div style={{ height: 44, background: '#edf1ed', borderRadius: 5, display: 'flex', alignItems: 'flex-end', overflow: 'hidden' }}>
                    <span style={{ display: 'block', width: '100%', height: `${Math.round(share * 100)}%`, background: share >= 0.9 ? '#e0a23a' : '#56a678' }} />
                  </div>
                  <div style={{ fontWeight: 700, marginTop: 2 }}>{free}</div>
                  <div style={{ color: '#8a968f' }}>{label}</div>
                </div>
              )
            })}
          </div>
        </div>
      ))}
      <p style={{ margin: '10px 0 0', color: '#8a968f', fontSize: 11 }}>Bars show how full each lot is expected to be; the number is the free spaces. Built from the class timetable (synthetic history) and the current count.</p>
    </section>
  )
}
