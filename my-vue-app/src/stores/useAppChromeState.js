import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import { useExamStatsStore } from './useExamStatsStore'
import {
  clearPendingAuthRedirect,
  consumePendingAuthRedirect
} from '../router/authRedirect'

function resolveWorkspaceMode(route) {
  if (route.name === 'wrong-book') return 'wrongBook'
  if (String(route.name || '').startsWith('mock-exam')) return 'mockExam'
  return 'practice'
}

function resolveWorkspacePath(mode) {
  if (mode === 'wrongBook') return '/wrong-book'
  if (mode === 'mockExam') return '/mock-exam'
  return '/practice'
}

export function useAppChromeState() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const examStatsStore = useExamStatsStore()

  const workspaceMode = computed(() => resolveWorkspaceMode(route))

  async function handleWorkspaceModeChange(mode) {
    const targetPath = resolveWorkspacePath(mode)
    if (targetPath === route.path) return
    await router.push(targetPath)
  }

  async function handleLogout() {
    auth.logout()

    if (route.meta?.requiresAuth) {
      await router.replace('/practice')
    }
  }

  watch(
    () => auth.isLoggedIn.value,
    async (loggedIn) => {
      if (!loggedIn) {
        examStatsStore.reset()
        clearPendingAuthRedirect()
        return
      }

      const pendingPath = consumePendingAuthRedirect()
      if (pendingPath && pendingPath !== route.fullPath) {
        await router.push(pendingPath)
      }
    }
  )

  watch(
    () => auth.avatarDialogOpen.value,
    async (isOpen) => {
      if (!isOpen || !auth.isLoggedIn.value) return

      try {
        await examStatsStore.load()
      } catch {
        // Keep the latest cached stats snapshot when refresh fails.
      }
    }
  )

  return {
    ...auth,
    workspaceMode,
    examStats: examStatsStore.statsPayload,
    examStatsLoading: examStatsStore.loading,
    handleWorkspaceModeChange,
    logout: handleLogout
  }
}
