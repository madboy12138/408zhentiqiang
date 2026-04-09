import { computed, reactive, ref } from 'vue'
import { router } from '../../router'
import {
  clearAdminAuthSession,
  readAdminAuthSession,
  subscribeAdminAuthSession,
  writeAdminAuthSession
} from '../../adapters/adminAuthSessionStorage'
import {
  clearPendingAdminAuthRedirect,
  consumePendingAdminAuthRedirect
} from '../../router/adminAuthRedirect'
import {
  ADMIN_LOGIN_PATH,
  resolveAdminPostLoginPath
} from '../../router/adminRoutePaths'
import {
  fetchCurrentAdminProfile,
  loginAdminWithPassword
} from '../../repositories/adminAuthRepository'

const sessionState = reactive({
  user: null,
  accessToken: ''
})

const booting = ref(false)
const loginLoading = ref(false)
const loginError = ref('')

let restorePromise = null
let unsubscribeAdminAuthSession = null

function applyStoredSession(session) {
  if (!session?.user || !session?.accessToken) {
    sessionState.user = null
    sessionState.accessToken = ''
    return
  }

  sessionState.user = session.user
  sessionState.accessToken = session.accessToken
}

function persistSession() {
  if (!sessionState.user || !sessionState.accessToken) {
    clearAdminAuthSession()
    return
  }

  writeAdminAuthSession({
    user: sessionState.user,
    accessToken: sessionState.accessToken
  })
}

function clearSession() {
  sessionState.user = null
  sessionState.accessToken = ''
  clearAdminAuthSession()
}

function ensureAdminAuthSubscription() {
  if (unsubscribeAdminAuthSession) return
  unsubscribeAdminAuthSession = subscribeAdminAuthSession((session) => {
    applyStoredSession(session)
  })
}

async function navigateAfterLogin() {
  const pendingPath = consumePendingAdminAuthRedirect()
  await router.replace(resolveAdminPostLoginPath(pendingPath))
}

export function useAdminAuthStore() {
  ensureAdminAuthSubscription()

  const isLoggedIn = computed(() => Boolean(sessionState.user && sessionState.accessToken))
  const adminUser = computed(() => sessionState.user)
  const accessToken = computed(() => sessionState.accessToken)

  async function restoreSession() {
    if (restorePromise) return restorePromise

    restorePromise = (async () => {
      booting.value = true
      try {
        const storedSession = readAdminAuthSession()
        if (!storedSession?.user || !storedSession?.accessToken) {
          clearSession()
          if (router.currentRoute.value.meta?.requiresAdminAuth) {
            await router.replace(ADMIN_LOGIN_PATH)
          }
          return false
        }

        applyStoredSession(storedSession)
        sessionState.user = await fetchCurrentAdminProfile(storedSession.accessToken)
        persistSession()
        return true
      } catch {
        clearSession()
        if (router.currentRoute.value.meta?.requiresAdminAuth) {
          await router.replace(ADMIN_LOGIN_PATH)
        }
        return false
      } finally {
        booting.value = false
        restorePromise = null
      }
    })()

    return restorePromise
  }

  async function submitLogin(payload) {
    loginLoading.value = true
    loginError.value = ''

    try {
      const result = await loginAdminWithPassword({
        account: String(payload?.account || '').trim(),
        password: String(payload?.password || '')
      })
      sessionState.user = result.user
      sessionState.accessToken = result.accessToken
      persistSession()
      await navigateAfterLogin()
      return true
    } catch (error) {
      clearSession()
      loginError.value = error?.message || '管理员登录失败，请稍后重试'
      return false
    } finally {
      loginLoading.value = false
    }
  }

  async function logout() {
    clearPendingAdminAuthRedirect()
    loginError.value = ''
    clearSession()
    await router.replace(ADMIN_LOGIN_PATH)
  }

  async function handleAuthExpired(message = '登录已过期，请重新进入管理台') {
    clearPendingAdminAuthRedirect()
    clearSession()
    loginError.value = message
    if (router.currentRoute.value.path !== ADMIN_LOGIN_PATH) {
      await router.replace(ADMIN_LOGIN_PATH)
    }
  }

  function clearLoginError() {
    loginError.value = ''
  }

  return {
    adminUser,
    accessToken,
    isLoggedIn,
    booting,
    loginLoading,
    loginError,
    restoreSession,
    submitLogin,
    logout,
    handleAuthExpired,
    clearLoginError
  }
}
