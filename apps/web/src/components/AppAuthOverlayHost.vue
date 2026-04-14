<script setup>
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AvatarDialog from './AvatarDialog.vue'
import ForgotPasswordDialog from './ForgotPasswordDialog.vue'
import LoginDialog from './LoginDialog.vue'
import { useAuth } from '../composables/useAuth'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'
import { buildExamSelectionLocation } from '../router/examRouteContext'
import { normalizeExamCode } from '../router/examRouteContext'
import { resolveExamSwitchSelectionTarget } from '../router/examSwitchRouteContext'
import { useExamStatsStore } from '../stores/useExamStatsStore'

const route = useRoute()
const router = useRouter()
const {
  loginDialogOpen,
  authDialogMode,
  loginLoading,
  loginError,
  closeLoginDialog,
  updateAuthDialogMode,
  openForgotDialog,
  forgotDialogOpen,
  forgotLoading,
  forgotError,
  forgotSuccess,
  forgotDevCode,
  closeForgotDialog,
  avatarDialogOpen,
  userName,
  userAccount,
  userAvatarValue,
  avatarSaving,
  avatarUploading,
  avatarError,
  avatarSuccess,
  accountDeleting,
  accountDeleteError,
  closeAvatarDialog,
  isLoggedIn,
  submitAuth,
  sendResetCode,
  submitResetPassword,
  saveProfile,
  uploadAvatarFile,
  deleteAccount
} = useAuth()
const examStatsStore = useExamStatsStore()
const { currentExamTitle } = useCurrentExamIdentity(route)

async function handleLoginSubmit(payload) {
  await submitAuth(payload)
}

async function handleRequestResetCode(account) {
  await sendResetCode(account)
}

async function handleResetPassword(payload) {
  await submitResetPassword(payload)
}

async function handleAvatarSubmit(payload) {
  await saveProfile(payload)
}

async function handleAvatarUpload(file) {
  await uploadAvatarFile(file)
}

async function handleDeleteAccount(password) {
  await deleteAccount(password)
}

async function handleExamChangeEntry() {
  closeAvatarDialog()
  await router.replace(buildExamSelectionLocation(resolveExamSwitchSelectionTarget(route)))
}

watch(
  () => avatarDialogOpen.value,
  async (isOpen) => {
    if (!isOpen || !isLoggedIn.value) return

    try {
      await examStatsStore.load({ examCode: normalizeExamCode(route.query?.exam) })
    } catch {
      // Keep the latest cached stats snapshot when refresh fails.
    }
  }
)

watch(
  () => isLoggedIn.value,
  (loggedIn) => {
    if (!loggedIn) {
      examStatsStore.reset()
    }
  }
)
</script>

<template>
  <LoginDialog
    :is-open="loginDialogOpen"
    :mode="authDialogMode"
    :loading="loginLoading"
    :error-text="loginError"
    :exam-title="currentExamTitle"
    @close="closeLoginDialog"
    @update:mode="updateAuthDialogMode"
    @submit="handleLoginSubmit"
    @forgot-password="openForgotDialog"
  />

  <ForgotPasswordDialog
    :is-open="forgotDialogOpen"
    :loading="forgotLoading"
    :error-text="forgotError"
    :success-text="forgotSuccess"
    :dev-code="forgotDevCode"
    @close="closeForgotDialog"
    @request-code="handleRequestResetCode"
    @submit="handleResetPassword"
  />

  <AvatarDialog
    :is-open="avatarDialogOpen"
    :user-name="userName"
    :user-account="userAccount"
    :current-avatar-value="userAvatarValue"
    :current-exam-title="currentExamTitle"
    :exam-stats="examStatsStore.statsPayload"
    :exam-stats-loading="examStatsStore.loading"
    :loading="avatarSaving"
    :upload-loading="avatarUploading"
    :error-text="avatarError"
    :success-text="avatarSuccess"
    :delete-loading="accountDeleting"
    :delete-error-text="accountDeleteError"
    @close="closeAvatarDialog"
    @submit="handleAvatarSubmit"
    @upload-avatar="handleAvatarUpload"
    @change-exam="handleExamChangeEntry"
    @delete-account="handleDeleteAccount"
  />
</template>
