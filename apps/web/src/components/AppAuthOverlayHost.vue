<script setup>
import { useRoute, useRouter } from 'vue-router'
import AvatarDialog from './AvatarDialog.vue'
import ForgotPasswordDialog from './ForgotPasswordDialog.vue'
import LoginDialog from './LoginDialog.vue'
import { useAuth } from '../composables/useAuth'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'
import { buildExamSelectionLocation } from '../router/examRouteContext'
import { resolveExamSwitchSelectionTarget } from '../router/examSwitchRouteContext'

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
  submitAuth,
  sendResetCode,
  submitResetPassword,
  saveProfile,
  uploadAvatarFile,
  deleteAccount
} = useAuth()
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
