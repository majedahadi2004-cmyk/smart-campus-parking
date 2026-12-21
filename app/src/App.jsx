import { useCallback, useEffect, useState } from 'react'
import { supabase, supabaseConfigReady } from './supabaseClient.js'
import { navigate, tabsForRole, useHashRoute } from './lib/routes.js'
import { roleLabel } from './lib/format.js'
import Overview from './screens/Overview.jsx'
import Gate from './screens/Gate.jsx'
import Activity from './screens/Activity.jsx'
import ReviewQueue from './screens/ReviewQueue.jsx'
import ReviewDecision from './screens/ReviewDecision.jsx'
import Permits from './screens/Permits.jsx'
import Staff from './screens/Staff.jsx'
import Driver from './screens/Driver.jsx'
import VisitorPasses from './screens/VisitorPasses.jsx'
import Violations from './screens/Violations.jsx'

function Login({ onLogin, busy, error }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [forgot, setForgot] = useState(false)

  async function submit(event) {
    event.preventDefault()
    await onLogin(email.trim(), password)
  }

  if (forgot) return <ForgotPassword initialEmail={email} onBack={() => setForgot(false)} />

  return (
    <main className="login-layout">
      <section className="login-panel" aria-labelledby="login-title">
        <div className="brand-mark" aria-hidden="true">P</div>
        <p className="eyebrow">SMART CAMPUS PARKING</p>
        <h1 id="login-title">Welcome back</h1>
        <p className="muted">Sign in with your campus parking account to view lot availability.</p>
        <form className="login-form" onSubmit={submit}>
          <label htmlFor="email">Email</label>
          <input
            autoComplete="username"
            id="email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@campus.edu"
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'login-error' : undefined}
            required
          />
          <label htmlFor="password">Password</label>
          <input
            autoComplete="current-password"
            id="password"
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'login-error' : undefined}
            required
          />
          {error && <p className="form-error" id="login-error" role="alert">{error}</p>}
          <button className="primary-button full-width" type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
          <button className="link-button forgot-link" type="button" onClick={() => setForgot(true)}>Forgot password?</button>
        </form>
        <p className="login-note">Accounts are created by an administrator. There is no public sign-up.</p>
        <a className="driver-link" href="#/driver">Driver view: where to park now →</a>
      </section>
      <aside className="login-art" aria-label="Parking availability overview">
        <div className="art-orbit orbit-one" />
        <div className="art-orbit orbit-two" />
        <div className="art-content">
          <span className="live-dot" /> CAMPUS PARKING, MADE CLEAR
          <p>Know where to park<br />before you arrive.</p>
          <div className="art-stat"><strong>2</strong><span>model parking lots</span></div>
        </div>
        <div className="road-line road-one" />
        <div className="road-line road-two" />
      </aside>
    </main>
  )
}

// Asks Supabase to email a reset link; the link opens SetNewPassword below.
function ForgotPassword({ initialEmail, onBack }) {
  const [email, setEmail] = useState(initialEmail)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const { error: resetError } = await supabase.auth.resetPasswordForEmail(email.trim(), { redirectTo: `${window.location.origin}/` })
    setBusy(false)
    if (resetError) setError(resetError.message)
    else setSent(true)
  }

  return (
    <main className="notice-page">
      <section className="notice-card" aria-labelledby="forgot-title">
        <p className="eyebrow">ACCOUNT RECOVERY</p>
        <h1 id="forgot-title">Forgot your password?</h1>
        {sent ? (
          // Same message whether or not the account exists, so nobody can test which emails are registered.
          <p className="muted" role="status">If this email has an account, a reset link is on its way. Open it on this device to choose a new password.</p>
        ) : (
          <>
            <p className="muted">Enter your account email and we will send you a link to set a new password.</p>
            <form className="login-form" onSubmit={submit}>
              <label htmlFor="forgot-email">Email</label>
              <input id="forgot-email" type="email" autoComplete="username" autoFocus value={email} onChange={(event) => setEmail(event.target.value)} aria-invalid={error ? true : undefined} aria-describedby={error ? 'forgot-error' : undefined} required />
              {error && <p className="form-error" id="forgot-error" role="alert">{error}</p>}
              <button className="primary-button full-width" type="submit" disabled={busy}>{busy ? 'Sending…' : 'Send reset link'}</button>
            </form>
          </>
        )}
        <button className="link-button forgot-link" type="button" onClick={onBack}>Back to sign in</button>
      </section>
    </main>
  )
}

// Read before the Supabase client clears the reset link's hash from the address bar.
const openedFromRecoveryLink = typeof window !== 'undefined' && window.location.hash.includes('type=recovery')

function SetNewPassword({ onDone }) {
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    if (password.length < 8) return setError('Use at least 8 characters.')
    if (password !== confirm) return setError('The two passwords do not match.')
    setBusy(true)
    setError('')
    const { error: updateError } = await supabase.auth.updateUser({ password })
    setBusy(false)
    if (updateError) setError(updateError.message)
    else onDone()
  }

  return (
    <main className="notice-page">
      <section className="notice-card" aria-labelledby="reset-title">
        <p className="eyebrow">ACCOUNT RECOVERY</p>
        <h1 id="reset-title">Set a new password</h1>
        <p className="muted">Choose a new password for your campus parking account.</p>
        <form className="login-form" onSubmit={submit}>
          <label htmlFor="new-password">New password</label>
          <input id="new-password" type="password" autoComplete="new-password" minLength={8} value={password} onChange={(event) => setPassword(event.target.value)} required />
          <label htmlFor="confirm-password">Confirm new password</label>
          <input id="confirm-password" type="password" autoComplete="new-password" minLength={8} value={confirm} onChange={(event) => setConfirm(event.target.value)} required />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="primary-button full-width" type="submit" disabled={busy}>
            {busy ? 'Saving…' : 'Save new password'}
          </button>
        </form>
      </section>
    </main>
  )
}

// Lot counts are shared by Overview and Gate, so switching tabs does not reload them.
function useLots() {
  const [lots, setLots] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(null)

  const reload = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    const { data, error: queryError } = await supabase
      .from('parking_lots')
      .select('id, name, capacity, occupied_count, is_active')
      .order('name')
    if (queryError) {
      if (!silent) {
        setError(queryError.message)
        setLots([])
      }
    } else {
      setError('')
      setLots(data ?? [])
      setLastUpdated(new Date())
    }
    if (!silent) setLoading(false)
  }, [])

  useEffect(() => { reload() }, [reload])
  // The model's bay sensors change the counts: refresh quietly every few seconds.
  useEffect(() => {
    const timer = window.setInterval(() => reload(true), 5000)
    return () => window.clearInterval(timer)
  }, [reload])
  return { lots, loading, error, lastUpdated, reload }
}

function ComingSoon({ title }) {
  return <section className="notice-card coming-soon"><p className="eyebrow">NOT BUILT YET</p><h1>{title}</h1><p>This screen is planned.</p></section>
}

function Shell({ user, profile, onSignOut }) {
  const route = useHashRoute()
  const tabs = tabsForRole(profile.role)
  const allowed = tabs.some((tab) => tab.id === route.tab)
  const current = allowed ? route.tab : 'overview'
  const lotsState = useLots()

  // Unknown or forbidden tab in the address bar: go back to Overview.
  useEffect(() => {
    if (!allowed) navigate('overview')
  }, [allowed])

  const screens = {
    overview: <Overview profile={profile} lotsState={lotsState} />,
    gate: <Gate lotsState={lotsState} />,
    activity: <Activity />,
    reviews: route.param
      ? <ReviewDecision reviewId={route.param} user={user} isAdmin={profile.role === 'admin'} />
      : <ReviewQueue isAdmin={profile.role === 'admin'} />,
    passes: <VisitorPasses user={user} />,
    violations: <Violations lots={lotsState.lots} />,
    permits: <Permits />,
    staff: <Staff user={user} />,
  }
  const tab = tabs.find((item) => item.id === current)
  const name = profile.display_name || user.email || 'User'

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content" onClick={(event) => { event.preventDefault(); document.getElementById('main-content')?.focus() }}>Skip to main content</a>
      <header className="topbar">
        <a className="wordmark" href="#/overview" aria-label="Campus Parking home">
          <span className="brand-mark small-mark" aria-hidden="true">P</span>
          <span>Campus<span className="wordmark-light">Parking</span></span>
        </a>
        <nav className="tabs" aria-label="Main">
          {tabs.map((item) => (
            <a key={item.id} href={`#/${item.id}`} className={item.id === current ? 'tab tab-active' : 'tab'} aria-current={item.id === current ? 'page' : undefined}>
              {item.label}
            </a>
          ))}
        </nav>
        <div className="topbar-right">
          <div className="signed-in"><span className="avatar-dot">{name.charAt(0).toUpperCase()}</span><span>{name} · {roleLabel(profile.role)}</span></div>
          <button className="quiet-button" onClick={onSignOut}>Sign out</button>
        </div>
      </header>

      <main className="dashboard-main" id="main-content" tabIndex={-1} key={`${current}/${route.param || ''}`}>
        {screens[current] ?? <ComingSoon title={tab?.label} />}
      </main>
      <footer className="footer"><span>Smart Campus Parking</span><span>CSCI490 · Prototype</span></footer>
    </div>
  )
}

export default function App() {
  const [session, setSession] = useState(null)
  const [profile, setProfile] = useState(null)
  const [booting, setBooting] = useState(true)
  const [busy, setBusy] = useState(false)
  const [authError, setAuthError] = useState('')
  const [profileError, setProfileError] = useState('')
  const [recovering, setRecovering] = useState(openedFromRecoveryLink)
  const route = useHashRoute()

  useEffect(() => {
    if (!supabase) return
    let active = true
    supabase.auth.getSession().then(({ data }) => {
      if (active) {
        setSession(data.session)
        setBooting(false)
      }
    })
    const { data: listener } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (event === 'PASSWORD_RECOVERY') setRecovering(true)
      if (event === 'SIGNED_OUT') setRecovering(false)
      // Token refreshes keep the same user; only reset the profile when the user changes.
      setSession((previous) => {
        if (previous?.user?.id !== nextSession?.user?.id) {
          setProfile(null)
          setProfileError('')
        }
        return nextSession
      })
    })
    return () => {
      active = false
      listener.subscription.unsubscribe()
    }
  }, [])

  const userId = session?.user?.id
  useEffect(() => {
    if (!userId || !supabase) {
      setProfile(null)
      return
    }
    let active = true
    async function loadProfile() {
      setProfileError('')
      const { data, error } = await supabase
        .from('profiles')
        .select('user_id, display_name, role, is_active')
        .eq('user_id', userId)
        .maybeSingle()
      if (!active) return
      if (error) setProfileError(error.message)
      else if (!data || !data.is_active) setProfileError('This account does not have an active staff profile. Ask your administrator for access.')
      else setProfile(data)
    }
    loadProfile()
    return () => { active = false }
  }, [userId])

  async function signIn(email, password) {
    setBusy(true)
    setAuthError('')
    const { error } = await supabase.auth.signInWithPassword({ email, password })
    if (error) {
      setAuthError(/invalid login credentials/i.test(error.message) ? 'Wrong email or password. Please try again.' : error.message)
    } else if (route.tab === 'signin') {
      navigate('overview')
    }
    setBusy(false)
  }

  async function signOut() {
    await supabase.auth.signOut()
    setProfile(null)
    navigate('signin')
  }

  if (!supabaseConfigReady) {
    return <main className="notice-page"><section className="notice-card"><p className="eyebrow">SETUP NEEDED</p><h1>Connect the app to Supabase</h1><p>Add the project URL and publishable key to the local <code>.env.local</code> file. Follow the setup steps in <code>README.md</code>, then restart the app.</p></section></main>
  }
  // The driver view needs no sign-in, so it comes before every account check.
  if (route.tab === 'driver') return <Driver />
  if (booting) return <main className="notice-page"><div className="empty-state"><span className="spinner" />Loading…</div></main>
  // Drivers far outnumber staff, so opening the site without a page in the
  // address shows the driver view. Staff sign in at #/signin; a link to a staff
  // page (for example #/reviews) also asks for sign-in first.
  if (!session) return route.tab ? <Login onLogin={signIn} busy={busy} error={authError} /> : <Driver />
  if (recovering) return <SetNewPassword onDone={() => setRecovering(false)} />
  if (profileError) return <main className="notice-page"><section className="notice-card"><p className="eyebrow">ACCOUNT ACCESS</p><h1>We couldn’t load your staff profile</h1><p>{profileError}</p><button className="quiet-button" onClick={signOut}>Sign out</button></section></main>
  if (!profile) return <main className="notice-page"><div className="empty-state"><span className="spinner" />Checking your staff profile…</div></main>
  return <Shell user={session.user} profile={profile} onSignOut={signOut} />
}
