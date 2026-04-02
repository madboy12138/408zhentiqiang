const STORAGE_KEY = 'auth.session.v1'
const AUTH_SESSION_EVENT = 'auth-session:changed'
import { createSessionStorageChannel } from '@408zhentiqiang/frontend-shared/session'

function normalizeAuthSession(session) {
  if (!session?.user || !session?.accessToken) return null
  return {
    user: session.user,
    accessToken: session.accessToken,
    refreshToken: session?.refreshToken || ''
  }
}

const authSessionChannel = createSessionStorageChannel({
  storageKey: STORAGE_KEY,
  eventName: AUTH_SESSION_EVENT,
  normalizeSession: normalizeAuthSession
})

export const readAuthSession = authSessionChannel.readSession
export const writeAuthSession = authSessionChannel.writeSession
export const clearAuthSession = authSessionChannel.clearSession
export const subscribeAuthSession = authSessionChannel.subscribeSession
