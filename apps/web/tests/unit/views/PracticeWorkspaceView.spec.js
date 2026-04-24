import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: {
    name: 'practice',
    path: '/practice',
    query: {
      exam: '408',
      section: 'cn',
      mode: 'practice'
    },
    meta: {}
  }
}))
const routerPushMock = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock
  })
}))

vi.mock('../../../src/components/QuestionDrawer.vue', () => ({
  default: {
    template: '<aside class="question-drawer-stub" />'
  }
}))

vi.mock('../../../src/views/SpecialPracticeView.vue', () => ({
  default: {
    emits: ['select', 'sync-drawer-list'],
    template: '<section class="special-practice-stub">专项训练</section>'
  }
}))

vi.mock('../../../src/composables/useAuth', () => ({
  useAuth: () => ({
    isLoggedIn: ref(true),
    userName: ref('Tester'),
    userAvatar: ref('avatar.png'),
    openLoginDialog: vi.fn()
  })
}))

vi.mock('../../../src/composables/useBoardUiState', () => ({
  useBoardUiState: () => ({
    selectedYear: ref(null),
    selectedQuestionUid: ref(''),
    selectedQuestionYear: ref(null),
    selectedTag: ref(''),
    drawerSourceWorkspace: ref('practice'),
    selectQuestion: vi.fn(),
    selectQuestionFromAny: vi.fn(),
    closeDrawer: vi.fn(),
    selectWrongQuestion: vi.fn()
  })
}))

vi.mock('../../../src/composables/useBoardActions', () => ({
  useBoardActions: () => ({
    selectQuestionFromPayload: vi.fn(),
    toggleWrongCollection: vi.fn(),
    navigateQuestionById: vi.fn(),
    onSelectOption: vi.fn(),
    updateSubjectiveDraft: vi.fn(),
    submitAnswer: vi.fn(),
    toggleAnalysis: vi.fn()
  })
}))

vi.mock('../../../src/composables/useQuestionBankLoader', () => ({
  useQuestionBankLoader: vi.fn()
}))

vi.mock('../../../src/composables/useQuestionBoardSelectors', () => ({
  useQuestionBoardSelectors: () => ({
    selectedQuestion: ref(null),
    allQuestionsWithState: ref([]),
    specialEmptyText: ref('暂无题目')
  })
}))

vi.mock('../../../src/stores/useQuestionBankStore', () => ({
  useQuestionBankStore: () => ({
    years: ref([]),
    loading: ref(false),
    requestStateBySubject: {},
    requestErrorBySubject: {},
    getQuestionsByYearCached: vi.fn(() => []),
    refreshAffectedYears: vi.fn()
  })
}))

vi.mock('../../../src/stores/app-shell/useAppShellPracticeBridge', () => ({
  useAppShellPracticeBridge: () => ({
    questionStatus: {},
    choiceAnswers: {},
    submittedMap: {},
    selectedOptionFor: vi.fn(() => ''),
    submittedFor: vi.fn(() => false),
    analysisVisibleFor: vi.fn(() => false),
    subjectiveDraftFor: vi.fn(() => ''),
    subjectiveAnswerFor: vi.fn(() => ''),
    submissionMetaFor: vi.fn(() => null),
    submissionSyncStateFor: vi.fn(() => 'idle'),
    submissionSyncErrorFor: vi.fn(() => ''),
    questionKey: vi.fn((question) => question?.question_uid || ''),
    setChoiceFor: vi.fn(),
    setSubjectiveDraftFor: vi.fn(),
    submitForQuestion: vi.fn(),
    toggleAnalysisFor: vi.fn(),
    syncQuestionStatusFromServer: vi.fn(),
    resetQuestionStatus: vi.fn(),
    retrySubmissionForQuestion: vi.fn()
  })
}))

vi.mock('../../../src/stores/app-shell/useAppShellWrongBookBridge', () => ({
  useAppShellWrongBookBridge: () => ({
    wrongCollection: {},
    wrongCollectionSavingByKey: {},
    wrongCollectionErrorText: ref(''),
    markWrongCollectionByKey: vi.fn(),
    toggleWrongByKey: vi.fn(),
    formatCollectionTime: vi.fn(() => ''),
    syncWrongCollectionFromServer: vi.fn(),
    resetWrongCollection: vi.fn()
  })
}))

async function mountView() {
  const { default: PracticeWorkspaceView } = await import('../../../src/views/PracticeWorkspaceView.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(PracticeWorkspaceView)
  app.mount(container)
  await nextTick()
  return { app, container }
}

describe('PracticeWorkspaceView exam context card', () => {
  beforeEach(() => {
    routeState.current = {
      name: 'practice',
      path: '/practice',
      query: {
        exam: '408',
        section: 'cn',
        mode: 'practice'
      },
      meta: {}
    }
    routerPushMock.mockReset()
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the current exam card and routes to exam selection with practice redirect', async () => {
    const { app, container } = await mountView()

    expect(container.textContent).toContain('408 计科')
    expect(container.textContent).toContain('计算机学科专业基础')

    container.querySelector('.exam-card .enter-exam-button').click()
    await nextTick()

    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/exam-select',
      query: {
        redirect: '/practice?exam=408&section=cn&mode=practice'
      }
    })
    app.unmount()
  })

  it('does not default to 408 when the route has no valid exam', async () => {
    routeState.current = {
      name: 'practice',
      path: '/practice',
      query: {},
      meta: {}
    }

    const { app, container } = await mountView()

    expect(container.textContent).toContain('选择考试科目')
    expect(container.textContent).toContain('选择考试')
    expect(container.textContent).not.toContain('408 计科')

    container.querySelector('.exam-card .enter-exam-button').click()
    await nextTick()

    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/exam-select',
      query: {
        redirect: '/practice'
      }
    })
    app.unmount()
  })
})
