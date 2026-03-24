import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import { useExamStatsStore } from './useExamStatsStore'
import {
  clearPendingAuthRedirect,
  consumePendingAuthRedirect
} from '../router/authRedirect'

// 应用壳层状态只关心“当前工作区是什么、登录后该跳去哪里、顶栏需要展示什么”。
// 题目选择和具体业务流转都留在各自 route feature 内处理。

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
    // 顶栏切工作区只做 route 级跳转，不直接碰各业务 store 内部状态。
    const targetPath = resolveWorkspacePath(mode)
    if (targetPath === route.path) return
    await router.push(targetPath)
  }

  async function handleLogout() {
    auth.logout()

    // 从受保护页面登出时，立刻回退到公开工作区，避免停留在无权限页面。
    if (route.meta?.requiresAuth) {
      await router.replace('/practice')
    }
  }

  watch(
    () => auth.isLoggedIn.value,
    async (loggedIn) => {
      if (!loggedIn) {
        // 登出后清掉统计缓存和待回跳地址，防止下一个用户继承上一个会话上下文。
        examStatsStore.reset()
        clearPendingAuthRedirect()
        return
      }

      // 登录成功后消费一次待回跳地址，让路由守卫和壳层各司其职。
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
        // 头像/资料弹窗里会展示整卷统计摘要，因此打开时主动刷新一次统计快照。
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
