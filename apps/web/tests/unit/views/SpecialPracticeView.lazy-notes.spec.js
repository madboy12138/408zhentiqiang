import { afterEach, describe, expect, it, vi } from 'vitest'
import { computed, createApp, nextTick, ref } from 'vue'

vi.mock('../../../src/components/special-practice/MyNotesPanel.vue', () => {
  throw new Error('MyNotesPanel should not be eagerly imported while notes mode is inactive')
})

vi.mock('../../../src/composables/pages/useSpecialPracticePage.js', () => ({
  useSpecialPracticePage() {
    return {
      currentSubject: ref('ds'),
      selectedChapterId: ref('all'),
      selectedPointId: ref('all'),
      keyword: ref(''),
      expandedChapterMap: ref({}),
      subjectNameMap: { ds: '数据结构' },
      currentTree: ref({
        chapters: []
      }),
      filteredTree: {
        chapters: []
      },
      selectedChapter: null,
      selectedPoint: null,
      selectedQuestions: [],
      guideChapters: [],
      currentGuideState: {
        guide: null,
        resolvedKind: 'empty',
        hasExactMatch: false,
        requestState: 'idle',
        errorText: ''
      },
      currentPanelTitle: computed(() => '数据结构专项'),
      groupedSelectedQuestions: [],
      pointStats: {},
      highlightKeyword: (value) => value,
      clearKeyword() {},
      pointProgressText: () => '0/0',
      contentMode: ref('practice'),
      isMobileLayout: ref(false),
      isSidebarOpen: ref(false),
      panelTransitionName: computed(() => 'panel-slide-right'),
      openSidebarDrawer() {},
      closeSidebarDrawer() {},
      showGuide() {},
      showPractice() {},
      showNotes() {},
      pickSubject() {},
      chooseChapter() {},
      handleChapterClick() {},
      choosePoint() {},
      choosePointByPointId() {
        return false
      },
      toggleChapter() {}
    }
  }
}))

async function mountView() {
  const { default: SpecialPracticeView } = await import('../../../src/views/SpecialPracticeView.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(SpecialPracticeView, {
    subjectConfig: [{ key: 'ds', name: '数据结构', tone: 'ds', icon: 'D' }],
    questions: [],
    selectedQuestionUid: '',
    activeQuestionYear: null,
    emptyText: '暂无题目数据。'
  })
  const errorHandler = vi.fn((error) => {
    throw error
  })
  app.config.errorHandler = errorHandler
  app.mount(container)
  await nextTick()
  return { app, container, errorHandler }
}

describe('SpecialPracticeView lazy notes loading', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('does not eagerly import the notes panel before notes mode is opened', async () => {
    const { app, container, errorHandler } = await mountView()

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('专项训练')
    expect(container.querySelector('.practice-main')).not.toBeNull()

    app.unmount()
  })
})
