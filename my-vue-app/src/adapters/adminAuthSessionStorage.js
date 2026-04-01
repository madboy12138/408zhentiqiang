const STORAGE_KEY = 'admin.auth.session.v1'
const ADMIN_AUTH_SESSION_EVENT = 'admin-auth-session:changed'

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.sessionStorage
}

function emitAdminAuthSessionChanged(session) {
  if (typeof window === 'undefined') return
  window.dispatchEvent(
    new CustomEvent(ADMIN_AUTH_SESSION_EVENT, {
      detail: session || null
    })
  )
}

export function readAdminAuthSession() {
  const storage = resolveStorage()
  if (!storage) return null

  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return null

    const parsed = JSON.parse(raw)
    if (!parsed?.user || !parsed?.accessToken) return null
    return {
      user: parsed.user,
      accessToken: parsed.accessToken
    }
  } catch {
    clearAdminAuthSession()
    return null
  }
}

export function writeAdminAuthSession(session) {
  const storage = resolveStorage()
  if (!storage) return

  if (!session?.user || !session?.accessToken) {
    clearAdminAuthSession()
    return
  }

  const normalizedSession = {
    user: session.user,
    accessToken: session.accessToken
  }
  storage.setItem(STORAGE_KEY, JSON.stringify(normalizedSession))
  emitAdminAuthSessionChanged(normalizedSession)
}

export function clearAdminAuthSession() {
  const storage = resolveStorage()
  if (!storage) return
  storage.removeItem(STORAGE_KEY)
  emitAdminAuthSessionChanged(null)
}

export function subscribeAdminAuthSession(listener) {
  if (typeof window === 'undefined' || typeof listener !== 'function') {
    return () => {}
  }

  const handler = (event) => {
    listener(event?.detail || null)
  }

  window.addEventListener(ADMIN_AUTH_SESSION_EVENT, handler)
  return () => {
    window.removeEventListener(ADMIN_AUTH_SESSION_EVENT, handler)
  }
}
