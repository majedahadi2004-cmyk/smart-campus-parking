// Shared pieces used across screens: decision tag, plate box, states, headers, form fields.
import { cloneElement } from 'react'

// A labelled form control with an optional hint and an error message written
// under it. The control gets the id, aria-invalid and aria-describedby, so a
// screen reader reads the label, the hint and the error together.
export function FormField({ id, label, hint, error, children }) {
  const hintId = hint ? `${id}-hint` : null
  const errorId = error ? `${id}-error` : null
  const describedBy = [hintId, errorId].filter(Boolean).join(' ') || undefined
  return (
    <div className={`field${error ? ' field-invalid' : ''}`}>
      <label className="field-label" htmlFor={id}>{label}</label>
      {cloneElement(children, { id, 'aria-invalid': error ? true : undefined, 'aria-describedby': describedBy })}
      {hint && <span className="field-hint" id={hintId}>{hint}</span>}
      {error && <span className="field-error" id={errorId}>{error}</span>}
    </div>
  )
}

// Move keyboard focus to the first field that has an error.
export function focusFirstError(errors, order) {
  const first = order.find((key) => errors[key])
  if (first) requestAnimationFrame(() => document.getElementById(first)?.focus())
}

// Confirmation after a save; read out by screen readers.
export function SuccessLine({ children, style }) {
  return <p className="success-line" role="status" style={style}><span aria-hidden="true">✔</span> {children}</p>
}

export const DECISIONS = ['allow', 'deny', 'review', 'inspect']

export function DecisionTag({ decision }) {
  return <span className={`decision-pill decision-${decision}`}>{decision}</span>
}

export function PlateBox({ plate }) {
  return <span className="plate-box">{plate || '—'}</span>
}

export function ErrorBanner({ title, detail, onRetry }) {
  return (
    <div className="error-banner" role="alert">
      <strong>{title}</strong>
      {detail && <span>{detail}</span>}
      {onRetry && <button type="button" onClick={onRetry}>Try again</button>}
    </div>
  )
}

export function EmptyState({ children }) {
  return <div className="empty-state">{children}</div>
}

export function LoadingState({ children = 'Loading…' }) {
  return <div className="empty-state"><span className="spinner" />{children}</div>
}

export function RefreshIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M20 11a8 8 0 0 0-14.8-3L4 10m0 0V5m0 5h5M4 13a8 8 0 0 0 14.8 3L20 14m0 0v5m0-5h-5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function RefreshButton({ onClick, busy }) {
  return (
    <button type="button" className="refresh-button" onClick={() => onClick()} disabled={busy}>
      <RefreshIcon />
      {busy ? 'Refreshing…' : 'Refresh'}
    </button>
  )
}

export function PageHeader({ eyebrow, title, count, subtitle, children }) {
  return (
    <section className="welcome-row">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>
          {title}
          {count !== undefined && <span className="count-badge">{count}</span>}
        </h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {children && <div className="page-actions">{children}</div>}
    </section>
  )
}

export function Toast({ children }) {
  return <div className="toast" role="status">{children}</div>
}

// An in-page "are you sure?" box. (window.confirm is blocked in some browsers and embedded views.)
export function ConfirmBox({ message, confirmLabel = 'Delete', busy = false, onConfirm, onCancel }) {
  return (
    <div className="confirm-backdrop" onClick={busy ? undefined : onCancel}>
      <div className="confirm-box" role="alertdialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <p>{message}</p>
        <div className="confirm-actions">
          <button type="button" className="secondary-button" onClick={onCancel} disabled={busy}>Cancel</button>
          <button type="button" className="danger-button" onClick={onConfirm} disabled={busy} autoFocus>{busy ? 'Deleting…' : confirmLabel}</button>
        </div>
      </div>
    </div>
  )
}
