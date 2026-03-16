/**
 * useAuth
 * 认证状态与登录弹窗流程管理（登录、登出、会话持久化）。
 */
import { computed, reactive, ref } from 'vue'
import {
  loginWithPassword,
  registerWithPassword,
  requestPasswordResetCode,
  resetPasswordWithCode,
  updateUserProfile,
  uploadUserAvatarImage,
  deleteCurrentAccount
} from '../services/authApi'

const STORAGE_KEY = 'auth.session.v1'

const authState = reactive({
  user: null,
  accessToken: ''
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
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (!parsed?.user || !parsed?.accessToken) return
    authState.user = parsed.user
    authState.accessToken = parsed.accessToken
  } catch {
    sessionStorage.removeItem(STORAGE_KEY)
    localStorage.removeItem(STORAGE_KEY)
  }
}

function persistSession() {
  if (!authState.user || !authState.accessToken) {
    sessionStorage.removeItem(STORAGE_KEY)
    localStorage.removeItem(STORAGE_KEY)
    return
  }
  sessionStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      user: authState.user,
      accessToken: authState.accessToken
    })
  )
  localStorage.removeItem(STORAGE_KEY)
}

readStoredSession()

export function useAuth() {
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
      const result =
        authDialogMode.value === 'register'
          ? await registerWithPassword(payload)
          : await loginWithPassword(payload)
      authState.user = result.user
      authState.accessToken = result.accessToken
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
      await deleteCurrentAccount({
        password,
        accessToken: authState.accessToken
      })
      authState.user = null
      authState.accessToken = ''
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
    logout
  }
}
