<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import AppTopBar from '../AppTopBar.vue'
import { useAppChromeState } from '../../stores/useAppChromeState'
import { normalizeExamCode } from '../../router/examRouteContext'

const {
  isLoggedIn,
  userName,
  userAvatar,
  currentExamTitle,
  openLoginDialog,
  openAvatarDialog,
  logout
} = useAppChromeState()

const route = useRoute()
const examCode = computed(() => normalizeExamCode(route.query?.exam))
</script>

<template>
  <header class="agent-app-header">
    <div class="agent-app-header__shell">
      <AppTopBar
        :is-logged-in="isLoggedIn"
        :user-name="userName"
        :user-avatar="userAvatar"
        :exam-title="currentExamTitle"
        :exam-code="examCode"
        :show-current-exam-entry="false"
        :show-workspace-nav="false"
        @login-click="openLoginDialog"
        @change-avatar-click="openAvatarDialog"
        @logout-click="logout"
      />
    </div>
  </header>
</template>

<style scoped>
.agent-app-header {
  position: sticky;
  top: 0;
  z-index: 50;
  width: 100%;
  border-bottom: 1px solid rgba(226, 232, 240, 0.9);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(248, 250, 252, 0.93) 100%);
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.035);
  backdrop-filter: blur(18px);
}

.agent-app-header__shell {
  width: min(1440px, 100%);
  margin: 0 auto;
  padding-inline: clamp(1rem, 2.2vw, 1.5rem);
  padding-block: 0.72rem;
}
</style>
