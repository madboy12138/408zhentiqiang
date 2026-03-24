const STORAGE_KEY = 'auth.session.v1'
const AUTH_SESSION_EVENT = 'auth-session:changed'

function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.sessionStorage
}

function emitAuthSessionChanged(session) {
  if (typeof window === 'undefined') return
  window.dispatchEvent(
    new CustomEvent(AUTH_SESSION_EVENT, {
      detail: session || null
    })
  )
}

export function readAuthSession() {
  const storage = resolveStorage()
  if (!storage) return null

  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return null

    const parsed = JSON.parse(raw)
    if (!parsed?.user || !parsed?.accessToken) return null
    return {
      user: parsed.user,
      accessToken: parsed.accessToken,
      refreshToken: parsed?.refreshToken || ''
    }
  } catch {
    clearAuthSession()
    return null
  }
}

export function writeAuthSession(session) {
  const storage = resolveStorage()
  if (!storage) return

  if (!session?.user || !session?.accessToken) {
    clearAuthSession()
    return
  }

  const normalizedSession = {
    user: session.user,
    accessToken: session.accessToken,
    refreshToken: session?.refreshToken || ''
  }
  storage.setItem(STORAGE_KEY, JSON.stringify(normalizedSession))
  emitAuthSessionChanged(normalizedSession)
}

export function clearAuthSession() {
  const storage = resolveStorage()
  if (!storage) return
  storage.removeItem(STORAGE_KEY)
  emitAuthSessionChanged(null)
}

export function subscribeAuthSession(listener) {
  if (typeof window === 'undefined' || typeof listener !== 'function') {
    return () => {}
  }

  const handler = (event) => {
    listener(event?.detail || null)
  }

  window.addEventListener(AUTH_SESSION_EVENT, handler)
  return () => {
    window.removeEventListener(AUTH_SESSION_EVENT, handler)
  }
}
