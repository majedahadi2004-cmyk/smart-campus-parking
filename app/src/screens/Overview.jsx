import Forecast from '../components/Forecast.jsx'
import { firstName, formatClock } from '../lib/format.js'
import { EmptyState, ErrorBanner, LoadingState, PageHeader, RefreshButton } from '../components/ui.jsx'

export function freeSpaces(lot) {
  return lot.is_active ? Math.max(0, lot.capacity - lot.occupied_count) : 0
}

// Lots with the most free spaces (several when tied). Empty when nothing is free.
export function recommendedLots(lots) {
  const open = lots.filter((lot) => lot.is_active)
  const best = Math.max(0, ...open.map(freeSpaces))
  if (best === 0) return []
  return open.filter((lot) => freeSpaces(lot) === best)
}

function LotCard({ lot, index }) {
  const available = freeSpaces(lot)
  const fill = lot.capacity > 0 ? Math.min(100, (lot.occupied_count / lot.capacity) * 100) : 0
  const isLow = available <= Math.ceil(lot.capacity * 0.15)

  return (
    <article className="lot-card">
      <div className="lot-card-top">
        <div className={`lot-icon lot-icon-${index % 2}`} aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <path d="M7 20V4h6.2a5.1 5.1 0 0 1 0 10.2H7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
        <span className={`status-pill ${lot.is_active ? 'status-active' : 'status-inactive'}`}>
          <span />{lot.is_active ? 'Open' : 'Closed'}
        </span>
      </div>
      <h2>{lot.name}</h2>
      <p className="lot-subtitle">Parking lot</p>
      <div className="spaces-line">
        <div><strong>{available}</strong><span> spaces available</span></div>
        <span className="capacity-label">of {lot.capacity}</span>
      </div>
      <div
        className="occupancy-track"
        role="progressbar"
        aria-label={`${lot.name} occupancy`}
        aria-valuemin="0"
        aria-valuemax={lot.capacity}
        aria-valuenow={lot.occupied_count}
      >
        <span className={isLow ? 'occupancy-fill occupancy-high' : 'occupancy-fill'} style={{ width: `${fill}%` }} />
      </div>
      <div className="occupancy-caption">
        <span>{lot.occupied_count} occupied</span>
        <span>{Math.round(fill)}% full</span>
      </div>
    </article>
  )
}

export default function Overview({ profile, lotsState }) {
  const { lots, loading, error, lastUpdated, reload } = lotsState
  const activeLots = lots.filter((lot) => lot.is_active)
  const totalCapacity = activeLots.reduce((sum, lot) => sum + lot.capacity, 0)
  const totalAvailable = activeLots.reduce((sum, lot) => sum + freeSpaces(lot), 0)
  const best = recommendedLots(lots)
  const name = firstName(profile.display_name)

  let recommendation = '—'
  let recommendationFoot = 'Most available spaces'
  if (!loading && activeLots.length) {
    if (best.length) {
      recommendation = best.map((lot) => lot.name).join(' / ')
      if (best.length > 1) recommendationFoot = 'Most available spaces · tied'
    } else {
      recommendationFoot = 'No free spaces'
    }
  }

  return (
    <>
      <PageHeader eyebrow="PARKING OVERVIEW" title={`Good day${name ? `, ${name}` : ''}.`} subtitle="Here’s the latest availability across campus.">
        <RefreshButton onClick={reload} busy={loading} />
      </PageHeader>

      <section className="summary-grid" aria-label="Parking summary">
        <article className="summary-card summary-primary"><span className="summary-label">Spaces available</span><strong>{loading ? '—' : totalAvailable}</strong><span className="summary-foot">Across all active lots</span><span className="summary-watermark" aria-hidden="true">P</span></article>
        <article className="summary-card"><span className="summary-label">Parking lots</span><strong>{loading ? '—' : activeLots.length}</strong><span className="summary-foot">{totalCapacity} total spaces</span><span className="summary-symbol" aria-hidden="true">⌖</span></article>
        <article className="summary-card"><span className="summary-label">Recommendation</span><strong className="recommendation-value">{recommendation}</strong><span className="summary-foot">{recommendationFoot}</span><span className="summary-symbol recommendation-symbol" aria-hidden="true">↗</span></article>
      </section>

      <section className="lots-section" aria-labelledby="lots-title">
        <div className="section-heading">
          <div><h2 id="lots-title">Campus lots</h2><p className="muted">Saved counts from your parking database</p></div>
          <span className="updated-label">{loading ? 'Refreshing…' : lastUpdated ? `Updated ${formatClock(lastUpdated)}` : 'Not refreshed yet'}</span>
        </div>
        {error && <ErrorBanner title="Couldn’t load parking lots." onRetry={reload} />}
        {loading && !lots.length ? (
          <LoadingState>Loading lot availability…</LoadingState>
        ) : !error && lots.length === 0 ? (
          <EmptyState>No parking lots have been added yet.</EmptyState>
        ) : (
          <div className="lot-grid">{lots.map((lot, index) => <LotCard key={lot.id} lot={lot} index={index} />)}</div>
        )}
      </section>
      <Forecast hours={12} />
      <p className="data-note"><span className="live-dot" /> Counts come from the bay sensors on the model through the gate service.</p>
    </>
  )
}
