import { useSyncExternalStore } from 'react'

// Hash router: the route lives in location.hash (#kit, #feedback, ...). No screens are imported here,
// so ui components can import navigate() without a cycle. Route -> screen map lives in App.tsx.

export const ROUTES = ['home', 'login', 'profile', 'choose', 'practise', 'finish', 'feedback', 'progress', 'supervisor', 'create', 'kit', 'assessment'] as const
export type Route = (typeof ROUTES)[number]

// Shows the small route nav on every screen. Turn off before the demo (it always shows on "kit").
export const DEV_NAV = false

function read(): Route {
  const h = window.location.hash.slice(1)
  return (ROUTES as readonly string[]).includes(h) ? (h as Route) : 'home'
}

function subscribe(cb: () => void) {
  window.addEventListener('hashchange', cb)
  return () => window.removeEventListener('hashchange', cb)
}

export function navigate(route: Route) {
  window.location.hash = route
  window.scrollTo(0, 0)
}

export function openInterviewFeedback(sessionId: string) {
  const url = new URL(window.location.href)
  url.searchParams.set('session', sessionId)
  history.replaceState(null, '', url)
  navigate('feedback')
}

export function useRoute(): Route {
  return useSyncExternalStore(subscribe, read)
}
