<script setup>
import { RouterView } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import LoginDialog from '../components/LoginDialog.vue'
import ForgotPasswordDialog from '../components/ForgotPasswordDialog.vue'
import AvatarDialog from '../components/AvatarDialog.vue'
import { useAppChromeState } from '../stores/useAppChromeState'

const {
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
  logout,
  examStats,
  examStatsLoading,
  workspaceMode,
  requiresLoginGate,
  handleWorkspaceModeChange
} = useAppChromeState()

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
</script>

<template>
  <div class="page">
    <AppTopBar
      :workspace-mode="workspaceMode"
      :is-logged-in="isLoggedIn"
      :user-name="userName"
      :user-avatar="userAvatar"
      @update:workspace-mode="handleWorkspaceModeChange"
      @login-click="openLoginDialog"
      @change-avatar-click="openAvatarDialog"
      @logout-click="logout"
    />

    <main class="main">
      <section v-if="requiresLoginGate" class="protected-gate" aria-live="polite">
        <div class="protected-gate-copy">
          <span class="protected-gate-eyebrow">需要登录</span>
          <h2>登录后继续前往当前页面</h2>
          <p>你的目标页面已经保留在这里，登录完成后会直接解锁，不会跳去其他工作区。</p>
        </div>
        <button type="button" class="protected-gate-btn" @click="openLoginDialog">登录后继续</button>
      </section>
      <RouterView v-else />
    </main>

    <footer class="footer">
      © 2026 408 真题墙 · All rights reserved. 本站内容仅用于学习交流。
    </footer>

    <LoginDialog
      :is-open="loginDialogOpen"
      :mode="authDialogMode"
      :loading="loginLoading"
      :error-text="loginError"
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
      :exam-stats="examStats"
      :exam-stats-loading="examStatsLoading"
      :loading="avatarSaving"
      :upload-loading="avatarUploading"
      :error-text="avatarError"
      :success-text="avatarSuccess"
      :delete-loading="accountDeleting"
      :delete-error-text="accountDeleteError"
      @close="closeAvatarDialog"
      @submit="handleAvatarSubmit"
      @upload-avatar="handleAvatarUpload"
      @delete-account="handleDeleteAccount"
    />
  </div>
</template>

<style scoped src="../styles/app-shell.css"></style>
