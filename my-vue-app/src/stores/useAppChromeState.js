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

// 根据当前路由推导顶栏应该高亮的工作区标识，
// 让壳层 UI 不需要关心具体路径细节，只依赖统一的 mode 值。
function resolveWorkspaceMode(route) {
  if (route.name === 'wrong-book') return 'wrongBook'
  if (String(route.name || '').startsWith('mock-exam')) return 'mockExam'
  return 'practice'
}

function normalizeYearQuery(value) {
  const numeric = Number(Array.isArray(value) ? value[0] : value || 0)
  return Number.isFinite(numeric) && numeric > 0 ? numeric : 0
}

// 把顶栏选择的工作区标识转换成实际要跳转的路由目标（string 或 { path, query }），
// 作为“UI 选项 -> 路由地址”的单一映射入口。
function resolveWorkspaceTarget(mode, route) {
  if (mode === 'wrongBook') return '/wrong-book'
  if (mode !== 'mockExam') return '/practice'

  // 只有当用户当前就在 mock-exam 子树内（session/result/review/landing），才允许把 year 作为上下文透传到 landing。
  // 从其它工作区（practice / wrong-book）切入 mock-exam 时，不继承 year，避免扩散 year 语义到非 mock-exam 工作区。
  if (!String(route?.name || '').startsWith('mock-exam')) return '/mock-exam'

  const year = normalizeYearQuery(route?.query?.year)
  if (year > 0) {
    return {
      path: '/mock-exam',
      query: { year: String(year) }
    }
  }

  return '/mock-exam'
}

function isSameTarget(route, target) {
  if (typeof target === 'string') {
    return String(route?.path || '') === target
  }

  const targetPath = String(target?.path || '')
  if (!targetPath) return false
  if (String(route?.path || '') !== targetPath) return false

  const targetYear = normalizeYearQuery(target?.query?.year)
  const routeYear = normalizeYearQuery(route?.query?.year)
  return targetYear === routeYear
}

// 应用壳层的组合式状态入口：
// 统一编排顶栏工作区切换、登录后回跳、登出回退，以及头像弹窗依赖的统计刷新。
export function useAppChromeState() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const examStatsStore = useExamStatsStore()

  const workspaceMode = computed(() => resolveWorkspaceMode(route))

  async function handleWorkspaceModeChange(mode) {
    // 顶栏切工作区只做 route 级跳转，不直接碰各业务 store 内部状态。
    const target = resolveWorkspaceTarget(mode, route)
    if (isSameTarget(route, target)) return
    await router.push(target)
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
        if (route.meta?.requiresAuth && route.path !== '/practice') {
          await router.replace('/practice')
        }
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
