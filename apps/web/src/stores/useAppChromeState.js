import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth'
import { useExamNavigationPreferences } from '../composables/useExamNavigationPreferences'
import { useCurrentExamIdentity } from '../composables/useCurrentExamIdentity'
import { useExamStatsStore } from './useExamStatsStore'
import {
  buildMockExamLandingLocation,
  isMockExamRoute,
  normalizeMockExamYear
} from '../router/mockExamRouteContext'
import { normalizeExamCode } from '../router/examRouteContext'
import { isStrongExamContextRoute, shouldShowExamSwitchEntry } from '../router/examSwitchRouteContext'
import {
  buildPracticeLocation,
  isPracticeRoute,
  isSpecialPracticeExamEnabled,
  readPracticeRouteSelection
} from '../router/practiceRouteContext'
import { buildWrongBookLocation, isWrongBookRoute, normalizeWrongBookSubject } from '../router/wrongBookRouteContext'
import { areRouteTargetsEqual } from '../router/routeTarget'

// 应用壳层状态只关心“当前工作区是什么、登录后该跳去哪里、顶栏需要展示什么”。
// 题目选择和具体业务流转都留在各自 route feature 内处理。

// 根据当前路由推导顶栏应该高亮的工作区标识，
// 让壳层 UI 不需要关心具体路径细节，只依赖统一的 mode 值。
function resolveWorkspaceMode(route) {
  const metaWorkspaceMode = String(route?.meta?.workspaceMode || '').trim()
  if (
    metaWorkspaceMode === 'wrongBook' ||
    metaWorkspaceMode === 'mockExam' ||
    metaWorkspaceMode === 'specialPractice'
  ) {
    return metaWorkspaceMode
  }
  if (isPracticeRoute(route)) return 'specialPractice'
  if (isWrongBookRoute(route)) return 'wrongBook'
  return 'mockExam'
}

// 把顶栏选择的工作区标识转换成实际要跳转的路由目标（string 或 { path, query }），
// 作为“UI 选项 -> 路由地址”的单一映射入口。
function resolveWorkspaceTarget(
  mode,
  route,
  { lastMockExamTarget = null, lastWrongBookTarget = null, lastPracticeTarget = null } = {}
) {
  const examCode = normalizeExamCode(route?.query?.exam)
  if (mode === 'specialPractice') {
    // 对未启用专项训练的考试，顶栏会隐藏该入口；兜底仍回模考首页避免空跳转。
    if (examCode && !isSpecialPracticeExamEnabled(examCode)) {
      return buildMockExamLandingLocation(0, examCode)
    }

    const lastPracticeTargetExam =
      typeof lastPracticeTarget === 'object' ? normalizeExamCode(lastPracticeTarget?.query?.exam) : ''
    if (
      typeof lastPracticeTarget === 'object' &&
      (!examCode || !lastPracticeTargetExam || lastPracticeTargetExam === examCode)
    ) {
      return lastPracticeTarget
    }

    if (!examCode) return '/practice'
    return buildPracticeLocation(readPracticeRouteSelection({ exam: examCode }))
  }
  if (mode === 'wrongBook') {
    const lastWrongBookTargetExam =
      typeof lastWrongBookTarget === 'object' ? normalizeExamCode(lastWrongBookTarget?.query?.exam) : ''
    if (
      typeof lastWrongBookTarget === 'object' &&
      (!examCode || !lastWrongBookTargetExam || lastWrongBookTargetExam === examCode)
    ) {
      return lastWrongBookTarget
    }

    if (!examCode) return '/wrong-book'
    return buildWrongBookLocation({
      examCode,
      section: normalizeWrongBookSubject(route?.query?.section, examCode)
    })
  }
  if (mode !== 'mockExam') {
    return examCode ? buildMockExamLandingLocation(0, examCode) : '/mock-exam'
  }

  const lastMockExamTargetExam =
    typeof lastMockExamTarget === 'object' ? normalizeExamCode(lastMockExamTarget?.query?.exam) : ''
  if (
    typeof lastMockExamTarget === 'object' &&
    (!examCode || !lastMockExamTargetExam || lastMockExamTargetExam === examCode)
  ) {
    return lastMockExamTarget
  }

  // 只有当用户当前就在 mock-exam 子树内（session/result/review/landing），才允许把 year 作为上下文透传到 landing。
  // 从其它工作区切入 mock-exam 时，不继承 year，避免扩散 year 语义到非 mock-exam 工作区。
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
  return areRouteTargetsEqual(route, target)
}

// 应用壳层的组合式状态入口：
// 统一编排顶栏工作区切换、登录后回跳，以及登出后的壳层状态回收。
export function useAppChromeState() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuth()
  const navigationPreferenceScopeKey = computed(() => String(auth.userAccount.value || 'guest').trim() || 'guest')
  const navigationPreferences = useExamNavigationPreferences(navigationPreferenceScopeKey)
  const examStatsStore = useExamStatsStore()
  const lastMockExamTarget = ref('/mock-exam')
  const lastWrongBookTarget = ref('/wrong-book')
  const lastPracticeTarget = ref('/practice')
  const { currentExamTitle, currentExamBrandTitle } = useCurrentExamIdentity(route)

  const workspaceMode = computed(() => resolveWorkspaceMode(route))
  const showCurrentExamEntry = computed(() => shouldShowExamSwitchEntry(route))
  const showSpecialPracticeTab = computed(() =>
    isSpecialPracticeExamEnabled(normalizeExamCode(route?.query?.exam))
  )
  const requiresLoginGate = computed(() => Boolean(route.meta?.requiresAuth && !auth.isLoggedIn.value))

  async function handleWorkspaceModeChange(mode) {
    // 顶栏切工作区只做 route 级跳转，不直接碰各业务 store 内部状态。
    const target = resolveWorkspaceTarget(mode, route, {
      lastMockExamTarget: lastMockExamTarget.value,
      lastWrongBookTarget: lastWrongBookTarget.value,
      lastPracticeTarget: lastPracticeTarget.value
    })
    if (isSameWorkspaceTarget(route, target)) return
    if (isStrongExamContextRoute(route)) {
      await router.replace(target)
      return
    }
    await router.push(target)
  }

  async function handleLogout() {
    auth.logout()
  }

  watch(
    () => [route.path, route.query?.exam, route.query?.year],
    () => {
      if (!isMockExamRoute(route)) return
      const examCode = normalizeExamCode(route.query?.exam)
      const year = normalizeMockExamYear(route.query?.year)
      if (year > 0 || examCode) {
        lastMockExamTarget.value = buildMockExamLandingLocation(year, examCode)
        return
      }
      if (lastMockExamTarget.value && lastMockExamTarget.value !== '/mock-exam') {
        return
      }
      lastMockExamTarget.value = '/mock-exam'
    },
    { immediate: true }
  )

  watch(
    () => [route.path, route.query?.exam, route.query?.section],
    () => {
      if (!String(route.path || '').startsWith('/wrong-book')) return
      const examCode = normalizeExamCode(route.query?.exam)
      if (examCode) {
        lastWrongBookTarget.value = buildWrongBookLocation({
          examCode,
          section: normalizeWrongBookSubject(route.query?.section, examCode)
        })
        return
      }
      if (lastWrongBookTarget.value && lastWrongBookTarget.value !== '/wrong-book') {
        return
      }
      lastWrongBookTarget.value = '/wrong-book'
    },
    { immediate: true }
  )

  watch(
    () => [
      route.path,
      route.query?.exam,
      route.query?.section,
      route.query?.chapter,
      route.query?.point,
      route.query?.mode
    ],
    () => {
      if (!isPracticeRoute(route)) return
      const examCode = normalizeExamCode(route.query?.exam)
      if (examCode) {
        lastPracticeTarget.value = buildPracticeLocation(readPracticeRouteSelection(route.query))
        return
      }
      if (lastPracticeTarget.value && lastPracticeTarget.value !== '/practice') {
        return
      }
      lastPracticeTarget.value = '/practice'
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
    () => [route.name, route.path, route.query?.exam],
    () => {
      if (!shouldShowExamSwitchEntry(route)) return
      const examCode = normalizeExamCode(route.query?.exam)
      if (!examCode) return
      navigationPreferences.recordRecent(examCode)
    },
    { immediate: true }
  )

  return {
    ...auth,
    currentExamTitle,
    currentExamBrandTitle,
    workspaceMode,
    showCurrentExamEntry,
    showSpecialPracticeTab,
    requiresLoginGate,
    handleWorkspaceModeChange,
    logout: handleLogout
  }
}
