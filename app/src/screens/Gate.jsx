import { useEffect, useRef, useState } from 'react'
import { supabase } from '../supabaseClient.js'
import { cleanReason, formatClock, percent } from '../lib/format.js'
import { DECISIONS, DecisionTag, PageHeader, PlateBox } from '../components/ui.jsx'
import ManualOpen from '../components/ManualOpen.jsx'

// Default: the gate service on port 8000 of the same computer that serves this
// page (localhost on the laptop, the laptop's address on a phone).
const checkerDefault = import.meta.env.VITE_PERMISSION_CHECK_URL
  || `${window.location.protocol}//${window.location.hostname}:8000/check-permission`
const keys = {
  stream: 'parking-camera-stream-url',
  snapshot: 'parking-camera-snapshot-url',
  checker: 'parking-permission-check-url',
  demo: 'parking-gate-demo-mode',
  device: 'parking-gate-device-camera', // 'on' = use this device's own camera (laptop webcam) instead of the ESP32-CAM
}
const readSetting = (key, fallback = '') => { try { return localStorage.getItem(key) || fallback } catch { return fallback } }
const writeSetting = (key, value) => { try { localStorage.setItem(key, value); return true } catch { return false } }

export const OUTCOME_LINE = {
  allow: 'Barrier opens. Entry recorded.',
  deny: 'Barrier stays down. The driver sees “Access denied”.',
  review: 'Barrier stays down. Sent to a security officer.',
  inspect: 'Barrier stays down. A security officer will check the car.',
}

function ParkingModel({ lot }) {
  const capacity = Math.max(0, Number(lot?.capacity || 0))
  const occupied = Math.max(0, Math.min(capacity, Number(lot?.occupied_count || 0)))
  const perRow = Math.max(1, Math.ceil(capacity / 2))
  const left = 40, width = 740, bayW = width / perRow, bayH = 92
  const rowY = [40, 218]
  const bays = Array.from({ length: capacity }, (_, i) => {
    const row = i < perRow ? 0 : 1
    const col = row === 0 ? i : i - perRow
    return { i, x: left + col * bayW, y: rowY[row], top: row === 0, parked: i < occupied }
  })
  const showNumbers = bayW >= 22
  return <div className="model-scene"><svg className="parking-model" viewBox="0 0 820 350" role="img" aria-label={`${capacity}-space parking model for ${lot?.name || 'parking lot'}, ${occupied} occupied`}>
    <defs><linearGradient id="asphalt" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#394943"/><stop offset="1" stopColor="#24362f"/></linearGradient><linearGradient id="carPaint" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#4fba84"/><stop offset="1" stopColor="#207250"/></linearGradient><filter id="lotShadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="13" stdDeviation="10" floodColor="#142b20" floodOpacity=".25"/></filter></defs>
    <g filter="url(#lotShadow)">
      <rect x="20" y="24" width="780" height="302" rx="18" fill="url(#asphalt)" stroke="#71817a" strokeWidth="3"/>
      <path d="M40 175H780" stroke="#e4c76a" strokeWidth="4" strokeDasharray="28 18"/>
      {bays.map(({ i, x, y, top, parked }) => <g key={i}>
        <rect x={x + 1.5} y={y} width={bayW - 3} height={bayH} rx="3" fill={parked ? '#2c5943' : '#ffffff04'} stroke={parked ? '#8bd2a4' : '#d9e3dc'} strokeWidth="1.6" strokeDasharray={parked ? '0' : '4 3'}/>
        {parked && <g>
          <rect x={x + bayW * 0.2} y={y + 14} width={bayW * 0.6} height={bayH - 28} rx={bayW * 0.18} fill="url(#carPaint)" stroke="#b6edc8" strokeWidth="1.2"/>
          <rect x={x + bayW * 0.27} y={top ? y + bayH - 34 : y + 20} width={bayW * 0.46} height="12" rx="2" fill="#bee2d5"/>
        </g>}
        {showNumbers && <text x={x + bayW / 2} y={top ? y + bayH - 4 : y + 10} textAnchor="middle" fill="#eaf1ec" fontSize="8.5" fontWeight="700">{i + 1}</text>}
      </g>)}
    </g></svg></div>
}

export function ResultCard({ result }) {
  return (
    <div className={`result-card result-${result.decision}`}>
      <DecisionTag decision={result.decision} />
      <PlateBox plate={result.plate} />
      <div className="result-text">
        <strong>{result.reason || 'No reason given'}{result.confidence !== undefined && result.confidence !== null && result.decision === 'review' ? ` (${percent(result.confidence)} confidence)` : ''}</strong>
        <span>{OUTCOME_LINE[result.decision]}</span>
      </div>
      {result.demo && <span className="demo-tag">Demo result, not saved</span>}
    </div>
  )
}

// Asks the camera for a snapshot. "no-cors" lets us see whether it answers even
// when it does not send CORS headers.
async function pingCamera(url) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 5000)
  try {
    await fetch(url, { mode: 'no-cors', cache: 'no-store', signal: controller.signal })
    return true
  } catch {
    return false
  } finally {
    clearTimeout(timer)
  }
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Browsers only allow the camera on https pages and on localhost.
const deviceCameraAllowed = () => Boolean(window.isSecureContext && navigator.mediaDevices?.getUserMedia)

// One JPEG frame from the live <video>, at the camera's full size.
function grabFrame(video) {
  return new Promise((resolve, reject) => {
    if (!video?.videoWidth) return reject(new Error('The camera has not started yet.'))
    const canvas = document.createElement('canvas')
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    canvas.getContext('2d').drawImage(video, 0, 0)
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('Could not take a photo from the camera.'))), 'image/jpeg', 0.92)
  })
}

export default function Gate({ lotsState }) {
  const { lots: allLots, reload } = lotsState
  const lots = allLots.filter((lot) => lot.is_active)
  const [streamUrl, setStreamUrl] = useState(() => readSetting(keys.stream))
  const [snapshotUrl, setSnapshotUrl] = useState(() => readSetting(keys.snapshot))
  const [checkerUrl, setCheckerUrl] = useState(() => readSetting(keys.checker) || checkerDefault)
  const [demoMode, setDemoMode] = useState(() => readSetting(keys.demo) === 'on')
  const [showSettings, setShowSettings] = useState(() => !readSetting(keys.snapshot) && !readSetting(keys.stream))
  const [selectedLotId, setSelectedLotId] = useState('')
  const [streamFailed, setStreamFailed] = useState(false)
  const [cameraStatus, setCameraStatus] = useState('unknown') // unknown | testing | connected | disconnected
  const [savedNote, setSavedNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [photoUrl, setPhotoUrl] = useState('')
  const [steps, setSteps] = useState([])
  const [result, setResult] = useState(null)
  const [cameraError, setCameraError] = useState(false)
  const [useDevice, setUseDevice] = useState(() => readSetting(keys.device) === 'on')
  const [deviceError, setDeviceError] = useState('')
  const videoRef = useRef(null)
  const photoRef = useRef('')
  const lot = lots.find((item) => item.id === selectedLotId) || lots[0]

  function step(message, status = 'done') {
    setSteps((items) => [...items, { id: `${Date.now()}-${Math.random()}`, message, status, at: new Date() }])
  }
  function finishRunning(status = 'done') {
    setSteps((items) => items.map((item) => (item.status === 'running' ? { ...item, status } : item)))
  }

  // Lot counts refresh every six seconds while this tab is open.
  useEffect(() => {
    const timer = window.setInterval(() => reload(true), 6000)
    return () => window.clearInterval(timer)
  }, [reload])
  useEffect(() => () => { if (photoRef.current) URL.revokeObjectURL(photoRef.current) }, [])

  // Live view from this device's own camera while that option is on.
  const deviceLive = useDevice && !demoMode
  useEffect(() => {
    if (!deviceLive) return undefined
    if (!deviceCameraAllowed()) {
      setDeviceError('This browser only allows the camera on https pages or on localhost. Open the app at http://localhost:3000 on this computer.')
      setCameraStatus('disconnected')
      return undefined
    }
    let stream
    let cancelled = false
    setDeviceError('')
    setCameraStatus('testing')
    navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false })
      .then((media) => {
        if (cancelled) { media.getTracks().forEach((track) => track.stop()); return }
        stream = media
        if (videoRef.current) videoRef.current.srcObject = media
        setCameraStatus('connected')
      })
      .catch((error) => {
        if (cancelled) return
        setDeviceError(error.name === 'NotAllowedError'
          ? 'Camera permission was blocked. Allow the camera for this site in the browser, then turn the option off and on again.'
          : `Could not start the camera: ${error.message || error.name}`)
        setCameraStatus('disconnected')
      })
    return () => {
      cancelled = true
      stream?.getTracks().forEach((track) => track.stop())
    }
  }, [deviceLive])

  async function testCamera(snapshot = snapshotUrl.trim(), stream = streamUrl.trim()) {
    if (demoMode || useDevice) return
    if (!snapshot && !stream) { setCameraStatus('unknown'); return }
    setCameraStatus('testing')
    const ok = await pingCamera(snapshot || stream)
    setCameraStatus(ok ? 'connected' : 'disconnected')
  }

  async function saveSettings(event) {
    event.preventDefault()
    const values = { [keys.stream]: streamUrl.trim(), [keys.snapshot]: snapshotUrl.trim(), [keys.checker]: checkerUrl.trim(), [keys.demo]: demoMode ? 'on' : 'off', [keys.device]: useDevice ? 'on' : 'off' }
    const ok = Object.entries(values).every(([key, value]) => writeSetting(key, value))
    setSavedNote(ok ? 'Settings saved.' : 'Could not save settings in this browser.')
    window.setTimeout(() => setSavedNote(''), 2500)
    setStreamFailed(false)
    await testCamera()
  }

  function setPhoto(blob) {
    if (photoRef.current) URL.revokeObjectURL(photoRef.current)
    const next = blob ? URL.createObjectURL(blob) : ''
    photoRef.current = next
    setPhotoUrl(next)
  }

  async function runDemo() {
    step('Demo: photo requested from the gate camera.', 'running')
    await pause(500)
    finishRunning()
    step('Demo: reading the plate and checking permits.', 'running')
    const { data, error } = await supabase
      .from('gate_events')
      .select('plate_number, decision, confidence, decision_reason')
      .order('occurred_at', { ascending: false })
      .limit(200)
    await pause(500)
    if (error || !data?.length) {
      finishRunning('error')
      step(error ? `Could not load sample gate events: ${error.message}` : 'No sample gate events to build a demo result from.', 'error')
      return
    }
    // Pick a decision first so all four results show up, then a matching sample row.
    const decision = DECISIONS[Math.floor(Math.random() * DECISIONS.length)]
    const pool = data.filter((row) => row.decision === decision)
    const row = (pool.length ? pool : data)[Math.floor(Math.random() * (pool.length || data.length))]
    finishRunning()
    step(`Plate read: ${row.plate_number} · ${percent(row.confidence)} confidence.`)
    step(`Decision: ${row.decision.toUpperCase()} · ${cleanReason(row.decision_reason)}.`)
    setResult({ decision: row.decision, plate: row.plate_number, reason: cleanReason(row.decision_reason), confidence: row.confidence, demo: true })
  }

  async function runReal() {
    if ((!useDevice && !snapshotUrl.trim()) || !checkerUrl.trim()) {
      step(useDevice ? 'Add a permission check service URL in Camera settings first.' : 'Add a snapshot URL and a permission check service URL in Camera settings first.', 'error')
      setShowSettings(true)
      return
    }
    step(useDevice ? 'Taking a photo with this device’s camera.' : 'Requesting a photo from the ESP32-CAM.', 'running')
    let image
    try {
      if (useDevice) {
        image = await grabFrame(videoRef.current)
      } else {
        const imageResponse = await fetch(snapshotUrl.trim(), { cache: 'no-store' })
        if (!imageResponse.ok) throw new Error(`Camera returned HTTP ${imageResponse.status}.`)
        image = await imageResponse.blob()
        if (!image.type.startsWith('image/')) throw new Error('Camera response was not an image.')
      }
    } catch (error) {
      finishRunning('error')
      step(error.message && !/fetch/i.test(error.message) ? error.message : 'Camera not reachable.', 'error')
      setCameraError(true)
      setCameraStatus('disconnected')
      return
    }
    setCameraStatus('connected')
    setPhoto(image)
    finishRunning()
    step(`Photo captured (${Math.round(image.size / 1024)} KB).`)
    step('Sending the photo for the permit check.', 'running')
    try {
      const form = new FormData()
      form.append('image', image, `parking-${Date.now()}.jpg`)
      if (lot?.id) form.append('lot_id', lot.id)
      const { data: auth } = await supabase.auth.getSession()
      const token = auth.session?.access_token
      const response = await fetch(checkerUrl.trim(), { method: 'POST', headers: token ? { Authorization: `Bearer ${token}` } : {}, body: form })
      if (!response.ok) throw new Error(`Permission service returned HTTP ${response.status}.`)
      const answer = await response.json()
      if (!DECISIONS.includes(answer.decision)) throw new Error('Service response must include decision: allow, deny, review, or inspect.')
      finishRunning()
      if (answer.plate_number) step(`Plate read: ${answer.plate_number}${answer.confidence !== undefined ? ` · ${percent(answer.confidence)} confidence` : ''}.`)
      step(`Decision: ${answer.decision.toUpperCase()}${answer.decision_reason ? ` · ${answer.decision_reason}` : ''}.`)
      if (answer.gate_event_id) step(`Gate event ${answer.gate_event_id} recorded.`)
      setResult({ decision: answer.decision, plate: answer.plate_number, reason: answer.decision_reason, confidence: answer.confidence })
      reload(true)
    } catch (error) {
      finishRunning('error')
      step(error.message || 'Permission service could not be reached.', 'error')
    }
  }

  async function captureAndCheck() {
    setBusy(true)
    setSteps([])
    setResult(null)
    setCameraError(false)
    try {
      if (demoMode) await runDemo()
      else await runReal()
    } finally {
      setBusy(false)
    }
  }

  const statusLabel = demoMode ? 'Demo mode' : { unknown: 'Not tested', testing: 'Testing…', connected: 'Connected', disconnected: 'Not connected' }[cameraStatus]
  const showStream = !demoMode && !useDevice && streamUrl.trim() && !streamFailed

  return (
    <>
      <PageHeader eyebrow="GATE CAMERA" title="Gate checks" subtitle="Capture a photo at the gate and check it against permits and visitor passes." />
      <ManualOpen />
      <div className="admin-layout">
        <article className="camera-card">
          <div className="camera-card-heading">
            <div><h3>{useDevice ? 'This device’s camera' : 'ESP32-CAM'}</h3><p>{useDevice ? 'Test camera · stands in for the gate camera' : 'Gate camera · Lot entrance'}</p></div>
            <span className={`camera-status ${cameraStatus === 'connected' && !demoMode ? 'camera-status-on' : ''} ${demoMode ? 'camera-status-demo' : ''}`}><i />{statusLabel}</span>
          </div>
          <div className="camera-view">
            {deviceLive && !deviceError
              ? <video ref={videoRef} className="device-video" autoPlay playsInline muted aria-label="Live view from this device's camera" />
              : deviceLive
                ? <div className="camera-placeholder"><div className="camera-placeholder-icon">◉</div><strong>Camera not available</strong><span>{deviceError}</span></div>
                : showStream
              ? <img src={streamUrl} alt="Live ESP32-CAM parking gate feed" onLoad={() => setCameraStatus('connected')} onError={() => { setStreamFailed(true); setCameraStatus('disconnected') }} />
              : <div className="camera-placeholder"><div className="camera-placeholder-icon">◉</div><strong>{demoMode ? 'Demo mode is on' : 'Camera feed is waiting'}</strong><span>{demoMode ? 'Checks use sample data and save nothing.' : 'Enter the ESP32-CAM stream URL in Camera settings.'}</span></div>}
            <div className="camera-view-tag"><span className="live-dot" />{demoMode ? 'DEMO' : 'LIVE FEED'}</div>
            {photoUrl && <div className="capture-thumb"><img src={photoUrl} alt="Most recent captured parking photo" /><span>Last capture</span></div>}
          </div>
          <div className="camera-actions">
            <button className="primary-button capture-button" type="button" onClick={captureAndCheck} disabled={busy}>{busy ? 'Checking…' : 'Capture and check'}</button>
            <button className="quiet-button config-save" type="button" onClick={() => setShowSettings((open) => !open)} aria-expanded={showSettings}>Camera settings</button>
          </div>

          {cameraError && (
            <div className="error-banner camera-error" role="alert">
              <strong>Camera not reachable.</strong>
              <span>Check the camera address in settings, then try again.</span>
              <button type="button" onClick={captureAndCheck} disabled={busy}>Try again</button>
            </div>
          )}
          {result && (
            <div className="gate-result">
              {result.decision === 'allow' && <p className="success-line">✔ Decision: <DecisionTag decision="allow" /> · barrier opening</p>}
              <ResultCard result={result} />
            </div>
          )}

          {showSettings && (
            <form className="camera-config" onSubmit={saveSettings}>
              <label>MJPEG stream URL<input type="url" placeholder="http://192.168.1.50:81/stream" value={streamUrl} onChange={(e) => { setStreamUrl(e.target.value); setStreamFailed(false) }} /></label>
              <label>Snapshot URL<input type="url" placeholder="http://192.168.1.50/capture" value={snapshotUrl} onChange={(e) => setSnapshotUrl(e.target.value)} /></label>
              <label className="config-wide">Permission check service URL<input type="url" placeholder="https://your-service/check-permission" value={checkerUrl} onChange={(e) => setCheckerUrl(e.target.value)} /></label>
              <label className="demo-switch config-wide">
                <input type="checkbox" checked={useDevice} onChange={(e) => { setUseDevice(e.target.checked); setDeviceError('') }} />
                <span><strong>Use this device’s camera</strong> · Live view and photos from this computer’s webcam instead of the ESP32-CAM, for testing. Works on http://localhost:3000 (browsers block the camera on plain http network addresses).</span>
              </label>
              <label className="demo-switch config-wide">
                <input type="checkbox" checked={demoMode} onChange={(e) => setDemoMode(e.target.checked)} />
                <span><strong>Demo mode</strong> · Show a random result built from the sample data instead of calling the camera. Nothing is saved.</span>
              </label>
              <div className="camera-config-actions">
                {savedNote && <span className="saved-note">{savedNote}</span>}
                <button className="primary-button capture-button" type="submit" disabled={cameraStatus === 'testing'}>{cameraStatus === 'testing' ? 'Testing camera…' : 'Save and test'}</button>
              </div>
              <p className="config-help">The service receives a multipart photo as <code>image</code> and optional <code>lot_id</code>. It should return JSON with <code>decision</code> (allow, deny, review, inspect), plus optional <code>plate_number</code>, <code>confidence</code>, <code>decision_reason</code>, and <code>gate_event_id</code>. Camera endpoints must allow requests from this app.</p>
            </form>
          )}
        </article>

        <div className="gate-side">
          <article className="model-card">
            <div className="model-heading">
              <div><h3>Live lot model</h3><p>{lot?.capacity ?? 0} spaces · occupancy from Supabase</p></div>
              <label className="lot-select-label">Lot<select value={lot?.id || ''} onChange={(e) => setSelectedLotId(e.target.value)}>{lots.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            </div>
            {lot ? <ParkingModel lot={lot} /> : <div className="model-empty">No active lot data.</div>}
            <div className="model-legend"><span><i className="legend-car" />Occupied count</span><span><i className="legend-open" />Available</span><strong>{lot ? Math.max(0, lot.capacity - lot.occupied_count) : 0} / {lot?.capacity ?? 0} open</strong></div>
            <p className="model-note">Supabase stores the lot count, not individual bay IDs. Occupied positions are representative.</p>
          </article>

          <article className="activity-card">
            <div className="activity-heading"><div><h3>Photo check timeline</h3><p>Each step of the current check</p></div><span className="timeline-live"><i />Live</span></div>
            {steps.length
              ? <ol className="activity-list">{steps.map((item) => <li key={item.id} className={`activity-item activity-${item.status}`}><span className="activity-marker" /><div><strong>{item.message}</strong><time>{formatClock(item.at, true)}</time></div></li>)}</ol>
              : <div className="activity-empty">No camera checks yet. Start one to track the process here.</div>}
          </article>
        </div>
      </div>
    </>
  )
}
