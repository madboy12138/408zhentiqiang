import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'
import { useExamStatsStore } from './useExamStatsStore'
import {
  buildMockExamLandingLocation,
  isMockExamRoute,
  isSameRouteTarget,
  normalizeMockExamYear
} from '../router/mockExamRouteContext'
import { normalizeExamCode } from '../router/examRouteContext'
import {
  buildPracticeLocation,
  isPracticeRoute,
  isSamePracticeTarget,
  readPracticeRouteSelection
} from '../router/practiceRouteContext'
import { buildWrongBookLocation, isWrongBookRoute, normalizeWrongBookSubject } from '../router/wrongBookRouteContext'

// 应用壳层状态只关心“当前工作区是什么、登录后该跳去哪里、顶栏需要展示什么”。
// 题目选择和具体业务流转都留在各自 route feature 内处理。

// 根据当前路由推导顶栏应该高亮的工作区标识，
// 让壳层 UI 不需要关心具体路径细节，只依赖统一的 mode 值。
function resolveWorkspaceMode(route) {
  if (isWrongBookRoute(route)) return 'wrongBook'
  if (isMockExamRoute(route)) return 'mockExam'
  return 'practice'
}

// 把顶栏选择的工作区标识转换成实际要跳转的路由目标（string 或 { path, query }），
// 作为“UI 选项 -> 路由地址”的单一映射入口。
function resolveWorkspaceTarget(mode, route, lastPracticeTarget = null) {
  const examCode = normalizeExamCode(route?.query?.exam)
  if (mode === 'practice') return lastPracticeTarget || buildPracticeLocation()
  if (mode === 'wrongBook') {
    if (!examCode) return '/wrong-book'
    return buildWrongBookLocation({
      examCode,
      section: normalizeWrongBookSubject(route?.query?.section ?? route?.query?.subject, examCode)
    })
  }
  if (mode !== 'mockExam') return buildPracticeLocation()

  // 只有当用户当前就在 mock-exam 子树内（session/result/review/landing），才允许把 year 作为上下文透传到 landing。
  // 从其它工作区（practice / wrong-book）切入 mock-exam 时，不继承 year，避免扩散 year 语义到非 mock-exam 工作区。
  if (!isMockExamRoute(route)) {
    if (!examCode) return '/mock-exam'
    return buildMockExamLandingLocation(0, examCode)
  }

  const year = normalizeMockExamYear(route?.query?.year)
  if (year > 0) {
    return buildMockExamLandingLocation(year, examCode)
  }

  return examCode ? buildMockExamLandingLocation(0, examCode) : '/mock-exam'
}

function isSameWorkspaceTarget(route, target) {
  if (typeof target === 'object' && String(target?.path || '') === '/practice') {
    return isSamePracticeTarget(route, target)
  }

  return isSameRouteTarget(route, target)
}

// 应用壳层的组合式状态入口：
// 统一编排顶栏工作区切换、登录后回跳、登出回退，以及头像弹窗依赖的统计刷新。
export function useAppChromeState() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const examStatsStore = useExamStatsStore()
  const lastPracticeTarget = ref(buildPracticeLocation())
  const { currentExamTitle, currentExamBrandTitle } = useCurrentExamIdentity(route)

  const workspaceMode = computed(() => resolveWorkspaceMode(route))
  const requiresLoginGate = computed(() => Boolean(route.meta?.requiresAuth && !auth.isLoggedIn.value))

  async function handleWorkspaceModeChange(mode) {
    // 顶栏切工作区只做 route 级跳转，不直接碰各业务 store 内部状态。
    const target = resolveWorkspaceTarget(mode, route, lastPracticeTarget.value)
    if (isSameWorkspaceTarget(route, target)) return
    await router.push(target)
  }

  async function handleLogout() {
    auth.logout()
  }

  watch(
    () => [
      route.path,
      route.query?.exam,
      route.query?.section,
      route.query?.subject,
      route.query?.chapter,
      route.query?.point,
      route.query?.mode
    ],
    () => {
      if (!isPracticeRoute(route)) return
      lastPracticeTarget.value = buildPracticeLocation(readPracticeRouteSelection(route.query))
    },
    { immediate: true }
  )

  watch(
    () => auth.isLoggedIn.value,
    async (loggedIn) => {
    if (!loggedIn) {
        // 登出后清掉统计缓存；受保护页面会原地展示登录门禁。
        examStatsStore.reset()
        return
      }
    }
  )

  watch(
    () => auth.avatarDialogOpen.value,
    async (isOpen) => {
      if (!isOpen || !auth.isLoggedIn.value) return

      try {
        // 头像/资料弹窗里会展示整卷统计摘要，因此打开时主动刷新一次统计快照。
        await examStatsStore.load({ examCode: normalizeExamCode(route.query?.exam) })
      } catch {
        // Keep the latest cached stats snapshot when refresh fails.
      }
    }
  )

  return {
    ...auth,
    currentExamTitle,
    currentExamBrandTitle,
    workspaceMode,
    examStats: examStatsStore.statsPayload,
    examStatsLoading: examStatsStore.loading,
    requiresLoginGate,
    handleWorkspaceModeChange,
    logout: handleLogout
  }
}
