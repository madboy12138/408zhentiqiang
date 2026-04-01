function resolveStorage() {
  if (typeof window === 'undefined') return null
  return window.sessionStorage
}

export function createSessionStorageChannel({ storageKey, eventName, normalizeSession } = {}) {
  function emitSessionChanged(session) {
    if (typeof window === 'undefined') return
    window.dispatchEvent(
      new CustomEvent(String(eventName || ''), {
        detail: session || null
      })
    )
  }

  function clearSession() {
    const storage = resolveStorage()
    if (!storage) return
    storage.removeItem(String(storageKey || ''))
    emitSessionChanged(null)
  }

  function readSession() {
    const storage = resolveStorage()
    if (!storage) return null

    try {
      const raw = storage.getItem(String(storageKey || ''))
      if (!raw) return null

      return normalizeSession?.(JSON.parse(raw)) || null
    } catch {
      clearSession()
      return null
    }
  }

  function writeSession(session) {
    const storage = resolveStorage()
    if (!storage) return

    const normalizedSession = normalizeSession?.(session) || null
    if (!normalizedSession) {
      clearSession()
      return
    }

    storage.setItem(String(storageKey || ''), JSON.stringify(normalizedSession))
    emitSessionChanged(normalizedSession)
  }

  function subscribeSession(listener) {
    if (typeof window === 'undefined' || typeof listener !== 'function') {
      return () => {}
    }

    const handler = (event) => {
      listener(event?.detail || null)
    }

    window.addEventListener(String(eventName || ''), handler)
    return () => {
      window.removeEventListener(String(eventName || ''), handler)
    }
  }

  return {
    readSession,
    writeSession,
    clearSession,
    subscribeSession
  }
}
