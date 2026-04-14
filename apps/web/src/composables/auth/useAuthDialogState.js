import { ref } from 'vue'
import { loginWithPassword, registerWithPassword } from '../../repositories/authRepository'
import { useAuthSessionState } from './useAuthSessionState'

const loginLoading = ref(false)
const loginError = ref('')
const loginDialogOpen = ref(false)
const authDialogMode = ref('login')

export function useAuthDialogState() {
  const { setSession } = useAuthSessionState()

  function openLoginDialog() {
    loginError.value = ''
    authDialogMode.value = 'login'
    loginDialogOpen.value = true
  }

  function openRegisterDialog() {
    loginError.value = ''
    authDialogMode.value = 'register'
    loginDialogOpen.value = true
  }

  function closeLoginDialog() {
    loginDialogOpen.value = false
    loginError.value = ''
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
      setSession(result)
      loginDialogOpen.value = false
      return true
    } catch (error) {
      loginError.value =
        error?.message || (authDialogMode.value === 'register' ? '注册失败，请稍后重试' : '登录失败，请稍后重试')
      return false
    } finally {
      loginLoading.value = false
    }
  }

  return {
    authDialogMode,
    closeLoginDialog,
    loginDialogOpen,
    loginError,
    loginLoading,
    openLoginDialog,
    openRegisterDialog,
    submitAuth,
    updateAuthDialogMode
  }
}
