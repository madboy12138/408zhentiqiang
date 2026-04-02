import { ref } from 'vue'
import { requestPasswordResetCode, resetPasswordWithCode } from '../../repositories/authRepository'
import { useAuthDialogState } from './useAuthDialogState'

const forgotDialogOpen = ref(false)
const forgotLoading = ref(false)
const forgotError = ref('')
const forgotDevCode = ref('')
const forgotSuccess = ref('')

export function useAuthRecoveryState() {
  const { authDialogMode, loginDialogOpen } = useAuthDialogState()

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

  return {
    closeForgotDialog,
    forgotDevCode,
    forgotDialogOpen,
    forgotError,
    forgotLoading,
    forgotSuccess,
    openForgotDialog,
    sendResetCode,
    submitResetPassword
  }
}
