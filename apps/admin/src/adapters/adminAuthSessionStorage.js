const STORAGE_KEY = 'admin.auth.session.v1'
const ADMIN_AUTH_SESSION_EVENT = 'admin-auth-session:changed'
import { createSessionStorageChannel } from '@408zhentiqiang/frontend-shared/session'

function normalizeAdminAuthSession(session) {
  if (!session?.user || !session?.accessToken) return null
  return {
    user: session.user,
    accessToken: session.accessToken
  }
}

const adminAuthSessionChannel = createSessionStorageChannel({
  storageKey: STORAGE_KEY,
  eventName: ADMIN_AUTH_SESSION_EVENT,
  normalizeSession: normalizeAdminAuthSession
})

export const readAdminAuthSession = adminAuthSessionChannel.readSession
export const writeAdminAuthSession = adminAuthSessionChannel.writeSession
export const clearAdminAuthSession = adminAuthSessionChannel.clearSession
export const subscribeAdminAuthSession = adminAuthSessionChannel.subscribeSession
