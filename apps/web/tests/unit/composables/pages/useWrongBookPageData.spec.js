import { createApp, nextTick, reactive, ref } from 'vue'

const authState = vi.hoisted(() => ({
  current: null
}))
const questionBankStoreState = vi.hoisted(() => ({
  current: null
}))
const practiceBridgeState = vi.hoisted(() => ({
  current: null
}))
const wrongBookBridgeState = vi.hoisted(() => ({
  current: null
}))
const selectorState = vi.hoisted(() => ({
  wrongCollectedQuestions: null
}))
const selectorCalls = vi.hoisted(() => [])

vi.mock('../../../../src/composables/useAuth.js', () => ({
  useAuth: () => authState.current
}))

vi.mock('../../../../src/stores/useQuestionBankStore.js', () => ({
  useQuestionBankStore: () => questionBankStoreState.current
}))

vi.mock('../../../../src/stores/app-shell/useAppShellPracticeBridge.js', () => ({
  useAppShellPracticeBridge: () => practiceBridgeState.current
}))

vi.mock('../../../../src/stores/app-shell/useAppShellWrongBookBridge.js', () => ({
  useAppShellWrongBookBridge: () => wrongBookBridgeState.current
}))

vi.mock('../../../../src/composables/useQuestionBoardSelectors.js', () => ({
  useQuestionBoardSelectors: (args) => {
    selectorCalls.push(args)
    return selectorState
  }
}))

async function flushPromises() {
  await Promise.resolve()
  await Promise.resolve()
  await nextTick()
}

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
  await flushPromises()
  return {
    exposed,
    async unmount() {
      app.unmount()
      el.remove()
      await flushPromises()
    }
  }
}

describe('useWrongBookPageData', () => {
  beforeEach(() => {
    selectorCalls.length = 0
    selectorState.wrongCollectedQuestions = ref([])
    authState.current = {
      isLoggedIn: ref(true)
    }
    questionBankStoreState.current = {
      ensureQuestionUids: vi.fn().mockResolvedValue([]),
      getQuestionsByUidsCached: vi.fn((uids) =>
        uids.map((uid, index) => ({
          questionUid: uid,
          year: 2026 - index
        }))
      ),
      getQuestionsByYearCached: vi.fn(() => [])
    }
    practiceBridgeState.current = reactive({
      questionStatus: {},
      choiceAnswers: {},
      submittedMap: {},
      questionKey: vi.fn((question) => String(question?.questionUid || '')),
      syncQuestionStatusFromServer: vi.fn().mockResolvedValue(undefined),
      resetQuestionStatus: vi.fn()
    })
    wrongBookBridgeState.current = reactive({
      wrongCollection: {
        '396:q-1': { collected: true }
      },
      formatCollectionTime: vi.fn(() => '刚刚'),
      syncWrongCollectionFromServer: vi.fn().mockResolvedValue(undefined),
      resetWrongCollection: vi.fn()
    })
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('syncs server-backed wrong book state after login and scopes uid hydration by examCode', async () => {
    const examCode = ref('396')
    const { useWrongBookPageData } = await import('../../../../src/composables/pages/useWrongBookPageData.js')
    const mounted = await mountComposable(() => useWrongBookPageData(examCode))

    expect(practiceBridgeState.current.syncQuestionStatusFromServer).toHaveBeenCalledWith({ allYears: true })
    expect(wrongBookBridgeState.current.syncWrongCollectionFromServer).toHaveBeenCalledWith({ preserveOnError: true })
    expect(questionBankStoreState.current.ensureQuestionUids).toHaveBeenCalledWith(['396:q-1'], {
      examCode: '396'
    })
    expect(selectorCalls).not.toHaveLength(0)

    await mounted.unmount()
  })

  it('resets only the remote-backed state after logout', async () => {
    const examCode = ref('396')
    const { useWrongBookPageData } = await import('../../../../src/composables/pages/useWrongBookPageData.js')
    const mounted = await mountComposable(() => useWrongBookPageData(examCode))

    practiceBridgeState.current.syncQuestionStatusFromServer.mockClear()
    wrongBookBridgeState.current.syncWrongCollectionFromServer.mockClear()
    questionBankStoreState.current.ensureQuestionUids.mockClear()

    authState.current.isLoggedIn.value = false
    await flushPromises()

    expect(practiceBridgeState.current.resetQuestionStatus).toHaveBeenCalledTimes(1)
    expect(wrongBookBridgeState.current.resetWrongCollection).toHaveBeenCalledTimes(1)
    expect(practiceBridgeState.current.syncQuestionStatusFromServer).not.toHaveBeenCalled()
    expect(wrongBookBridgeState.current.syncWrongCollectionFromServer).not.toHaveBeenCalled()
    expect(questionBankStoreState.current.ensureQuestionUids).not.toHaveBeenCalled()

    await mounted.unmount()
  })

  it('hydrates newly collected wrong question uids when the collection changes', async () => {
    const examCode = ref('396')
    wrongBookBridgeState.current.wrongCollection = reactive({})

    const { useWrongBookPageData } = await import('../../../../src/composables/pages/useWrongBookPageData.js')
    const mounted = await mountComposable(() => useWrongBookPageData(examCode))

    questionBankStoreState.current.ensureQuestionUids.mockClear()

    wrongBookBridgeState.current.wrongCollection['396:q-9'] = { collected: true }
    await flushPromises()

    expect(questionBankStoreState.current.ensureQuestionUids).toHaveBeenCalledWith(['396:q-9'], {
      examCode: '396'
    })

    await mounted.unmount()
  })
})
