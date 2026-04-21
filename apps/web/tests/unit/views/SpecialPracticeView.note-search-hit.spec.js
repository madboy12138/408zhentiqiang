import { afterEach, describe, expect, it, vi } from 'vitest'
import { computed, createApp, nextTick, ref } from 'vue'

const choosePointByPointIdMock = vi.hoisted(() => vi.fn(() => true))
const clearKeywordMock = vi.hoisted(() => vi.fn())
const showNotesMock = vi.hoisted(() => vi.fn())

vi.mock('../../../src/components/special-practice/NoteSearchHits.vue', async () => {
  const { defineComponent, h } = await import('vue')

  return {
    default: defineComponent({
      emits: ['pick'],
      setup(_, { emit }) {
        return () =>
          h(
            'button',
            {
              class: 'mock-note-hit',
              onClick: () => emit('pick', { pointId: '408-DS-1-1' })
            },
            'pick'
          )
      }
    })
  }
})

vi.mock('../../../src/composables/pages/useSpecialPracticePage.js', () => ({
  useSpecialPracticePage() {
    return {
      currentSubject: ref('cn'),
      selectedChapterId: ref('all'),
      selectedPointId: ref('all'),
      keyword: ref('KMP'),
      expandedChapterMap: ref({}),
      subjectNameMap: { cn: '计算机网络' },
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
      currentPanelTitle: computed(() => '计算机网络专项'),
      groupedSelectedQuestions: [],
      pointStats: {},
      highlightKeyword: (value) => value,
      clearKeyword: clearKeywordMock,
      pointProgressText: () => '0/0',
      contentMode: ref('practice'),
      isMobileLayout: ref(false),
      isSidebarOpen: ref(false),
      panelTransitionName: computed(() => 'panel-slide-right'),
      openSidebarDrawer() {},
      closeSidebarDrawer() {},
      showGuide() {},
      showPractice() {},
      showNotes: showNotesMock,
      pickSubject() {},
      chooseChapter() {},
      handleChapterClick() {},
      choosePoint() {},
      choosePointByPointId: choosePointByPointIdMock,
      toggleChapter() {}
    }
  }
}))

async function mountView() {
  const { default: SpecialPracticeView } = await import('../../../src/views/SpecialPracticeView.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(SpecialPracticeView, {
    subjectConfig: [{ key: 'cn', name: '计算机网络', tone: 'cn', icon: 'N' }],
    questions: [],
    selectedQuestionUid: '',
    activeQuestionYear: null,
    emptyText: '暂无题目数据。'
  })
  app.mount(container)
  await nextTick()
  return { app, container }
}

describe('SpecialPracticeView note hit pick', () => {
  afterEach(() => {
    choosePointByPointIdMock.mockClear()
    clearKeywordMock.mockClear()
    showNotesMock.mockClear()
    document.body.innerHTML = ''
    vi.resetModules()
  })

  it('delegates note hit navigation by pointId before opening notes mode', async () => {
    const { app, container } = await mountView()

    container.querySelector('.mock-note-hit')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()

    expect(choosePointByPointIdMock).toHaveBeenCalledWith('408-DS-1-1')
    expect(clearKeywordMock).toHaveBeenCalledTimes(1)
    expect(showNotesMock).toHaveBeenCalledTimes(1)

    app.unmount()
  })
})
