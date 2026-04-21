<script setup>
import { computed } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import AppTopBar from '../components/AppTopBar.vue'
import { useAppChromeState } from '../stores/useAppChromeState'
import { buildExamSelectionLocation, normalizeExamCode } from '../router/examRouteContext'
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
  showSpecialPracticeTab,
  openLoginDialog,
  openAvatarDialog,
  logout,
  workspaceMode,
  requiresLoginGate,
  handleWorkspaceModeChange
} = useAppChromeState()
const route = useRoute()
const router = useRouter()
const currentExamCode = computed(() => normalizeExamCode(route.query?.exam))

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
          :show-special-practice-tab="showSpecialPracticeTab"
          :is-logged-in="isLoggedIn"
          :user-name="userName"
          :user-avatar="userAvatar"
          :exam-title="currentExamTitle"
          :exam-code="currentExamCode"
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
              <h2>登录后继续</h2>
              <p>登录后继续当前内容。</p>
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
