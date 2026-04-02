import { computed, reactive } from 'vue'
import { refreshAuthSession } from '../../repositories/authRepository'
import {
  clearAuthSession,
  readAuthSession,
  subscribeAuthSession,
  writeAuthSession
} from '../../adapters/authSessionStorage'

const authState = reactive({
  user: null,
  accessToken: '',
  refreshToken: ''
})

function applyStoredSession(session) {
  if (!session?.user || !session?.accessToken) {
    authState.user = null
    authState.accessToken = ''
    authState.refreshToken = ''
    return
  }

  authState.user = session.user
  authState.accessToken = session.accessToken
  authState.refreshToken = session?.refreshToken || ''
}

function persistSession() {
  if (!authState.user || !authState.accessToken) {
    clearAuthSession()
    return
  }

  writeAuthSession({
    user: authState.user,
    accessToken: authState.accessToken,
    refreshToken: authState.refreshToken
  })
}

function readStoredSession() {
  applyStoredSession(readAuthSession())
}

readStoredSession()

let unsubscribeAuthSession = null

function ensureAuthSessionSubscription() {
  if (unsubscribeAuthSession) return
  unsubscribeAuthSession = subscribeAuthSession((session) => {
    applyStoredSession(session)
  })
}

export function useAuthSessionState() {
  ensureAuthSessionSubscription()

  const isLoggedIn = computed(() => Boolean(authState.user && authState.accessToken))
  const userName = computed(() => authState.user?.name || '')
  const userAccount = computed(() => authState.user?.account || '')
  const userAvatar = computed(() => {
    const customAvatar = authState.user?.avatar
    if (customAvatar) return customAvatar

    const seed = authState.user?.account || authState.user?.name || authState.user?.id || 'user'
    return `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(seed)}`
  })
  const userAvatarValue = computed(() => authState.user?.avatarValue || '')

  function setSession(result) {
    authState.user = result?.user || null
    authState.accessToken = result?.accessToken || ''
    authState.refreshToken = result?.refreshToken || ''
    persistSession()
  }

  function clearSession() {
    authState.user = null
    authState.accessToken = ''
    authState.refreshToken = ''
    persistSession()
  }

  return {
    authState,
    isLoggedIn,
    userName,
    userAccount,
    userAvatar,
    userAvatarValue,
    applyStoredSession,
    clearSession,
    persistSession,
    readStoredSession,
    refreshAuthSession,
    setSession
  }
}
