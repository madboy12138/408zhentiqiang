import { ref } from 'vue'
import {
  deleteCurrentAccount,
  updateUserProfile,
  uploadUserAvatarImage
} from '../../repositories/authRepository'
import { useAuthSessionState } from './useAuthSessionState'

const avatarDialogOpen = ref(false)
const avatarSaving = ref(false)
const avatarUploading = ref(false)
const avatarError = ref('')
const avatarSuccess = ref('')
const accountDeleting = ref(false)
const accountDeleteError = ref('')

export function useAuthProfileState() {
  const { authState, clearSession, persistSession } = useAuthSessionState()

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
      clearSession()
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
    accountDeleteError,
    accountDeleting,
    avatarDialogOpen,
    avatarError,
    avatarSaving,
    avatarSuccess,
    avatarUploading,
    closeAvatarDialog,
    deleteAccount,
    openAvatarDialog,
    saveProfile,
    uploadAvatarFile
  }
}
