import { useEffect, useState } from 'react'

// Tabs in top-bar order, and which roles may open each one.
export const TABS = [
  { id: 'overview', label: 'Overview', roles: ['admin', 'staff', 'security'] },
  { id: 'gate', label: 'Gate', roles: ['admin'] },
  { id: 'reviews', label: 'Reviews', roles: ['admin', 'security'] },
  { id: 'activity', label: 'Activity', roles: ['admin'] },
  { id: 'passes', label: 'Visitor passes', roles: ['admin', 'staff', 'security'] },
  { id: 'violations', label: 'Violations', roles: ['admin', 'security'] },
  { id: 'permits', label: 'Permits', roles: ['admin'] },
  { id: 'staff', label: 'Staff', roles: ['admin'] },
]

export function tabsForRole(role) {
  return TABS.filter((tab) => tab.roles.includes(role))
}

// "#/reviews/abc" → { tab: 'reviews', param: 'abc' }. Hashes that do not start
// with "#/" (such as a Supabase reset link) are left alone.
export function parseHash(hash = window.location.hash) {
  if (!hash.startsWith('#/')) return { tab: null, param: null }
  const [tab, param] = hash.slice(2).split('/')
  return { tab: tab || null, param: param ? decodeURIComponent(param) : null }
}

export function navigate(tab, param) {
  const next = `#/${tab}${param ? `/${encodeURIComponent(param)}` : ''}`
  if (window.location.hash !== next) window.location.hash = next
}

export function useHashRoute() {
  const [route, setRoute] = useState(() => parseHash())
  useEffect(() => {
    const update = () => setRoute(parseHash())
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return route
}
