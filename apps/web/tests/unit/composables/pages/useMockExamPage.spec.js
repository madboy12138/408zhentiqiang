import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: null
}))
const routerPushMock = vi.hoisted(() => vi.fn())
const routerReplaceMock = vi.hoisted(() => vi.fn())
const authState = vi.hoisted(() => ({
  current: null
}))
const questionBankStoreState = vi.hoisted(() => ({
  current: null
}))
const landingStoreState = vi.hoisted(() => ({
  current: null
}))
const presentationState = vi.hoisted(() => ({
  current: null
}))
const overviewPanelState = vi.hoisted(() => ({
  current: null
}))
const eventStreamState = vi.hoisted(() => ({
  connect: vi.fn(),
  disconnect: vi.fn()
}))
const loadOverviewStatsMock = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock,
    replace: routerReplaceMock
  })
}))

vi.mock('../../../../src/composables/useAuth.js', () => ({
  useAuth: () => ({
    isLoggedIn: authState.current.isLoggedIn,
    userAccount: authState.current.userAccount,
    openLoginDialog: vi.fn()
  })
}))

vi.mock('../../../../src/stores/useQuestionBankStore.js', () => ({
  useQuestionBankStore: () => questionBankStoreState.current
}))

vi.mock('../../../../src/stores/useMockExamLandingStore.js', () => ({
  useMockExamLandingStore: () => landingStoreState.current
}))

vi.mock('../../../../src/composables/useQuestionBankLoader.js', () => ({
  useQuestionBankLoader: vi.fn()
}))

vi.mock('../../../../src/composables/useMockExamLandingPresentation.js', () => ({
  useMockExamLandingPresentation: () => presentationState.current
}))

vi.mock('../../../../src/composables/useMockExamGlobalOverview.js', () => ({
  useMockExamGlobalOverview: () => ({
    globalOverviewPanel: overviewPanelState.current
  })
}))

vi.mock('../../../../src/composables/useExamEventStream.js', () => ({
  useExamEventStream: () => eventStreamState
}))

vi.mock('../../../../src/repositories/statsRepository.js', () => ({
  fetchOverviewStats: (...args) => loadOverviewStatsMock(...args)
}))

async function mountComposable(factory) {
  let exposed
  const el = document.createElement('div')
  document.body.appendChild(el)
  const app = createApp({
    setup() {
      exposed = factory()
      return () => null
    }
  })
  app.mount(el)
  await Promise.resolve()
  await nextTick()
  return {
    exposed,
    unmount() {
      app.unmount()
      el.remove()
    }
  }
}

describe('useMockExamPage', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
    routeState.current = reactive({
      path: '/mock-exam',
      query: { year: '2024' }
    })
    authState.current = {
      isLoggedIn: ref(true),
      userAccount: ref('tester')
    }
    routerPushMock.mockReset()
    routerReplaceMock.mockReset()
    eventStreamState.connect.mockReset()
    eventStreamState.disconnect.mockReset()
    loadOverviewStatsMock.mockReset()
    loadOverviewStatsMock.mockResolvedValue(null)
    questionBankStoreState.current = {
      years: ref([2026, 2025, 2024])
    }
    landingStoreState.current = {
      currentSession: ref(null),
      historyItems: ref([]),
      statsPayload: ref(null),
      historyHydratedOnce: ref(true),
      currentSessionErrorText: ref(''),
      historyErrorText: ref(''),
      statsErrorText: ref(''),
      loadLandingData: vi.fn().mockResolvedValue(null),
      startExam: vi.fn().mockResolvedValue(99),
      resetLandingState: vi.fn()
    }
    presentationState.current = {
      recommendation: ref({ year: 2024, action: 'start' }),
      heroActionResolved: ref(true),
      heroBannerActionMode: ref('start'),
      selectedYearSummary: ref(''),
      heroBannerText: ref(''),
      selectedYearUpdatingSession: ref(null),
      selectedYearReviewSession: ref(null),
      selectedYearHistoryRows: ref([]),
      selectedYearCard: ref(null),
      selectedYearFocusFacts: ref([]),
      dashboardStats: ref([]),
      launchChecklist: ['check'],
      primaryActionLabel: ref('开始 2024 年模考')
    }
    overviewPanelState.current = ref({ title: 'overview' })
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('hydrates selectedYear from the route query and normalizes invalid years', async () => {
    const { useMockExamPage } = await import('../../../../src/composables/pages/useMockExamPage.js')
    const mounted = await mountComposable(() => useMockExamPage())

    expect(mounted.exposed.selectedYear.value).toBe(2024)
    expect(routerReplaceMock).not.toHaveBeenCalled()

    mounted.unmount()

    routeState.current = reactive({
      path: '/mock-exam',
      query: { year: '2099' }
    })

    const mountedInvalid = await mountComposable(() => useMockExamPage())

    expect(mountedInvalid.exposed.selectedYear.value).toBe(2026)
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2026' }
    })

    mountedInvalid.unmount()
  })

  it('updates the route query and propagates year through mock-exam navigation', async () => {
    const { useMockExamPage } = await import('../../../../src/composables/pages/useMockExamPage.js')
    const mounted = await mountComposable(() => useMockExamPage())

    mounted.exposed.updateSelectedYear(2025)
    expect(routerReplaceMock).toHaveBeenCalledWith({
      path: '/mock-exam',
      query: { year: '2025' }
    })

    mounted.exposed.openHistoryResult({ id: 7, year: 2025 })
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam/result/7',
      query: { year: '2025' }
    })

    mounted.exposed.openHistoryReview({ id: 8, year: 2025, status: 'submitted' })
    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/mock-exam/review/8',
      query: { scope: 'reviewable', from: 'landing', year: '2025' }
    })

    mounted.unmount()
  })
})
