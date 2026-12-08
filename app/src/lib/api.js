import { supabase } from '../supabaseClient.js'

// The Python service (python/app). Staff changes go through its /api routes,
// which check the role and validate the data on the server before saving.
export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(status, message, fields = null) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

// api('/passes', { method: 'POST', body: {...} }) → the JSON answer, or throws ApiError.
export async function api(path, { method = 'GET', body } = {}) {
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let response
  try {
    response = await fetch(`${API_URL}/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new ApiError(0, `The server at ${API_URL} could not be reached. Start the Python service (python folder: .venv\\Scripts\\python -m uvicorn app.main:app --port 8000).`)
  }
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, payload?.error?.message || payload?.detail || `The server answered HTTP ${response.status}.`, payload?.error?.fields || null)
  }
  return payload
}
