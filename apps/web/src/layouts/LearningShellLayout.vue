<script setup>
import { RouterView, useRoute, useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import { useAppChromeState } from '../stores/useAppChromeState'
import { buildExamSelectionLocation } from '../router/examRouteContext'
import { resolveExamSwitchSelectionTarget } from '../router/examSwitchRouteContext'

const {
  isLoggedIn,
  userName,
  userAccount,
  userAvatar,
  userAvatarValue,
  currentExamTitle,
  currentExamBrandTitle,
  showCurrentExamEntry,
  openLoginDialog,
  openAvatarDialog,
  logout,
  workspaceMode,
  requiresLoginGate,
  handleWorkspaceModeChange
} = useAppChromeState()
const route = useRoute()
const router = useRouter()

function resolveShellRouteKey(route) {
  const routeName = String(route?.name || 'shell-page')
  const params = JSON.stringify(route?.params || {})
  return `${routeName}:${params}`
}

async function handleChangeSubjectClick() {
  if (!showCurrentExamEntry.value) return
  await router.push(buildExamSelectionLocation(resolveExamSwitchSelectionTarget(route)))
}
</script>

<template>
  <div class="page">
    <header class="app-header">
      <div class="topbar-shell">
        <AppTopBar
          :workspace-mode="workspaceMode"
          :show-current-exam-entry="showCurrentExamEntry"
          :is-logged-in="isLoggedIn"
          :user-name="userName"
          :user-avatar="userAvatar"
          :exam-title="currentExamTitle"
          @update:workspace-mode="handleWorkspaceModeChange"
          @login-click="openLoginDialog"
          @change-subject-click="handleChangeSubjectClick"
          @change-avatar-click="openAvatarDialog"
          @logout-click="logout"
        />
      </div>
    </header>

    <div class="page-shell">
      <main class="main">
        <Transition name="shell-content" mode="out-in">
          <section v-if="requiresLoginGate" key="login-gate" class="protected-gate" aria-live="polite">
            <div class="protected-gate-copy">
              <span class="protected-gate-eyebrow">需要登录</span>
              <h2>登录后继续前往当前页面</h2>
              <p>你的目标页面已经保留在这里，登录完成后会直接解锁，不会跳去其他工作区。</p>
            </div>
            <button type="button" class="protected-gate-btn" @click="openLoginDialog">登录后继续</button>
          </section>
          <div v-else key="workspace-page" class="shell-route-stage">
            <RouterView v-slot="{ Component, route }">
              <Transition name="shell-route" mode="out-in">
                <component :is="Component" :key="resolveShellRouteKey(route)" />
              </Transition>
            </RouterView>
          </div>
        </Transition>
      </main>

      <footer class="footer">
        © 2026 {{ currentExamBrandTitle }} · All rights reserved. 本站内容仅用于学习交流。
      </footer>
    </div>
  </div>
</template>

<style scoped src="../styles/app-shell.css"></style>
