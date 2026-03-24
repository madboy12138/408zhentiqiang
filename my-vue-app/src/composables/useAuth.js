/**
 * useAuth
 * 认证状态与登录弹窗流程管理（登录、登出、会话持久化）。
 */
import { computed, reactive, ref } from 'vue'
import {
  loginWithPassword,
  refreshAuthSession,
  registerWithPassword,
  requestPasswordResetCode,
  resetPasswordWithCode,
  updateUserProfile,
  uploadUserAvatarImage,
  deleteCurrentAccount
} from '../repositories/authRepository'
import {
  clearAuthSession,
  readAuthSession,
  subscribeAuthSession,
  writeAuthSession
} from '../adapters/authSessionStorage'

const authState = reactive({
  user: null,
  accessToken: '',
  refreshToken: ''
})

const loginLoading = ref(false)
const loginError = ref('')
const loginDialogOpen = ref(false)
const authDialogMode = ref('login')
const forgotDialogOpen = ref(false)
const forgotLoading = ref(false)
const forgotError = ref('')
const forgotDevCode = ref('')
const forgotSuccess = ref('')
const avatarDialogOpen = ref(false)
const avatarSaving = ref(false)
const avatarUploading = ref(false)
const avatarError = ref('')
const avatarSuccess = ref('')
const accountDeleting = ref(false)
const accountDeleteError = ref('')

function readStoredSession() {
  const session = readAuthSession()
  applyStoredSession(session)
}

function applyStoredSession(session) {
  // 内存态始终以 storage 快照为准重建，保证页面刷新、跨标签页同步
  // 和显式登出都落到同一套状态收敛逻辑上。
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
  // 只有“用户信息 + accessToken”同时存在时才持久化；
  // 否则直接清空 storage，避免留下半有效会话。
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

readStoredSession()

let unsubscribeAuthSession = null

function ensureAuthSessionSubscription() {
  if (unsubscribeAuthSession) return
  // 这里订阅 storage 变化，让同一浏览器里的多个标签页能共享登录态变化。
  unsubscribeAuthSession = subscribeAuthSession((session) => {
    applyStoredSession(session)
  })
}

export function useAuth() {
  ensureAuthSessionSubscription()
  const isLoggedIn = computed(() => Boolean(authState.user && authState.accessToken))
  const userName = computed(() => authState.user?.name || '')
  const userAccount = computed(() => authState.user?.account || '')
  const userAvatar = computed(() => {
    const customAvatar = authState.user?.avatar
    if (customAvatar) return customAvatar

    // 未上传自定义头像时使用可复现的默认头像，保证同一账号刷新后仍然稳定。
    const seed = authState.user?.account || authState.user?.name || authState.user?.id || 'user'
    return `https://api.dicebear.com/7.x/thumbs/svg?seed=${encodeURIComponent(seed)}`
  })
  const userAvatarValue = computed(() => authState.user?.avatarValue || '')

  function openLoginDialog() {
    loginError.value = ''
    authDialogMode.value = 'login'
    loginDialogOpen.value = true
  }

  function closeLoginDialog() {
    loginDialogOpen.value = false
    loginError.value = ''
  }

  function openForgotDialog() {
    forgotError.value = ''
    forgotSuccess.value = ''
    forgotDevCode.value = ''
    loginDialogOpen.value = false
    forgotDialogOpen.value = true
  }

  function closeForgotDialog() {
    forgotDialogOpen.value = false
    forgotError.value = ''
    forgotSuccess.value = ''
    forgotDevCode.value = ''
  }

  function updateAuthDialogMode(nextMode) {
    authDialogMode.value = nextMode === 'register' ? 'register' : 'login'
    loginError.value = ''
  }

  async function submitAuth(payload) {
    loginLoading.value = true
    loginError.value = ''
    try {
      // 登录和注册共用同一条提交流程，差别只体现在调用的 repository 和错误文案。
      const result =
        authDialogMode.value === 'register'
          ? await registerWithPassword(payload)
          : await loginWithPassword(payload)
      authState.user = result.user
      authState.accessToken = result.accessToken
      authState.refreshToken = result.refreshToken || ''
      persistSession()
      loginDialogOpen.value = false
      return true
    } catch (error) {
      loginError.value = error?.message || (authDialogMode.value === 'register' ? '注册失败，请稍后重试' : '登录失败，请稍后重试')
      return false
    } finally {
      loginLoading.value = false
    }
  }

  async function sendResetCode(account) {
    forgotLoading.value = true
    forgotError.value = ''
    forgotSuccess.value = ''
    try {
      const result = await requestPasswordResetCode({ account })
      forgotDevCode.value = result.devCode || ''
      forgotSuccess.value = result.message || '验证码已发送'
      return true
    } catch (error) {
      forgotError.value = error?.message || '获取验证码失败，请稍后重试'
      return false
    } finally {
      forgotLoading.value = false
    }
  }

  async function submitResetPassword(payload) {
    forgotLoading.value = true
    forgotError.value = ''
    forgotSuccess.value = ''
    try {
      // 重置成功后直接把用户送回登录态，减少额外跳转和手动切换模式。
      const result = await resetPasswordWithCode(payload)
      forgotSuccess.value = result.message || '密码重置成功'
      forgotDialogOpen.value = false
      loginDialogOpen.value = true
      authDialogMode.value = 'login'
      return true
    } catch (error) {
      forgotError.value = error?.message || '重置密码失败，请稍后重试'
      return false
    } finally {
      forgotLoading.value = false
    }
  }

  function logout() {
    authState.user = null
    authState.accessToken = ''
    authState.refreshToken = ''
    persistSession()
  }

  function openAvatarDialog() {
    avatarError.value = ''
    avatarSuccess.value = ''
    accountDeleteError.value = ''
    avatarDialogOpen.value = true
  }

  function closeAvatarDialog() {
    avatarDialogOpen.value = false
    avatarError.value = ''
    avatarSuccess.value = ''
    accountDeleteError.value = ''
  }

  async function saveProfile(payload) {
    if (!authState.accessToken || !authState.user) return false
    avatarSaving.value = true
    avatarError.value = ''
    avatarSuccess.value = ''

    try {
      // 资料保存成功后立即回写内存和 storage，会话里展示的昵称/头像保持同步。
      const result = await updateUserProfile({
        name: payload?.name,
        avatar: payload?.avatar,
        accessToken: authState.accessToken
      })
      authState.user = result.user
      persistSession()
      avatarSuccess.value = result.message || '个人资料已更新'
      return true
    } catch (error) {
      avatarError.value = error?.message || '更新个人资料失败，请稍后重试'
      return false
    } finally {
      avatarSaving.value = false
    }
  }

  async function uploadAvatarFile(file) {
    if (!authState.accessToken || !authState.user || !file) return false
    avatarUploading.value = true
    avatarError.value = ''
    avatarSuccess.value = ''

    try {
      // 上传头像和资料保存共用同一份用户状态源，成功后统一落回 session 持久化。
      const result = await uploadUserAvatarImage({
        file,
        accessToken: authState.accessToken
      })
      authState.user = result.user
      persistSession()
      avatarSuccess.value = result.message || '头像已上传并保存'
      return true
    } catch (error) {
      avatarError.value = error?.message || '上传头像失败，请稍后重试'
      return false
    } finally {
      avatarUploading.value = false
    }
  }

  async function deleteAccount(password) {
    if (!authState.accessToken || !authState.user) return false
    accountDeleting.value = true
    accountDeleteError.value = ''

    try {
      // 注销成功后必须同步清掉内存态和 storage，防止页面残留旧 token。
      await deleteCurrentAccount({
        password,
        accessToken: authState.accessToken
      })
      authState.user = null
      authState.accessToken = ''
      authState.refreshToken = ''
      persistSession()
      avatarDialogOpen.value = false
      avatarSuccess.value = ''
      return true
    } catch (error) {
      accountDeleteError.value = error?.message || '注销账号失败，请稍后重试'
      return false
    } finally {
      accountDeleting.value = false
    }
  }

  return {
    isLoggedIn,
    userName,
    userAccount,
    userAvatar,
    userAvatarValue,
    loginDialogOpen,
    loginLoading,
    loginError,
    authDialogMode,
    forgotDialogOpen,
    forgotLoading,
    forgotError,
    forgotDevCode,
    forgotSuccess,
    avatarDialogOpen,
    avatarSaving,
    avatarUploading,
    avatarError,
    avatarSuccess,
    accountDeleting,
    accountDeleteError,
    openLoginDialog,
    closeLoginDialog,
    openForgotDialog,
    closeForgotDialog,
    openAvatarDialog,
    closeAvatarDialog,
    updateAuthDialogMode,
    submitAuth,
    sendResetCode,
    submitResetPassword,
    saveProfile,
    uploadAvatarFile,
    deleteAccount,
    refreshAuthSession,
    logout
  }
}
