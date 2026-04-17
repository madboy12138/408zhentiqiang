import { computed } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getSectionOptions } from '../../../src/admin/utils/examConfig.js'

const searchExistingQuestionsMock = vi.hoisted(() => vi.fn())
const getAuthoringMetadataMock = vi.hoisted(() => vi.fn())
const getExistingQuestionDraftMock = vi.hoisted(() => vi.fn())
const generateGradingRubricDraftMock = vi.hoisted(() => vi.fn())
const previewQuestionDraftMock = vi.hoisted(() => vi.fn())
const publishQuestionDraftMock = vi.hoisted(() => vi.fn())
const saveQuestionMarkdownMock = vi.hoisted(() => vi.fn())
const uploadQuestionImageMock = vi.hoisted(() => vi.fn())
const emitQuestionBankUpdateMock = vi.hoisted(() => vi.fn())
const handleAuthExpiredMock = vi.hoisted(() => vi.fn())
const replaceMock = vi.hoisted(() => vi.fn())
const routerState = vi.hoisted(() => ({
  currentRoute: { value: { query: { exam: '408' } } }
}))

vi.mock('../../../src/repositories/adminAuthoringRepository.js', () => ({
  searchExistingQuestions: searchExistingQuestionsMock,
  getAuthoringMetadata: getAuthoringMetadataMock,
  getExistingQuestionDraft: getExistingQuestionDraftMock,
  generateGradingRubricDraft: generateGradingRubricDraftMock,
  previewQuestionDraft: previewQuestionDraftMock,
  publishQuestionDraft: publishQuestionDraftMock,
  saveQuestionMarkdown: saveQuestionMarkdownMock,
  uploadQuestionImage: uploadQuestionImageMock
}))

vi.mock('../../../src/utils/questionBankSync.js', () => ({
  emitQuestionBankUpdate: emitQuestionBankUpdateMock
}))

vi.mock('../../../src/stores/admin/useAdminAuthStore.js', () => ({
  useAdminAuthStore: () => ({
    accessToken: { value: 'token' },
    handleAuthExpired: handleAuthExpiredMock
  })
}))

vi.mock('vue-router', () => ({
  useRoute: () => routerState.currentRoute.value,
  useRouter: () => ({
    replace: replaceMock
  })
}))

async function loadStoreModule() {
  vi.resetModules()
  return await import('../../../src/admin/composables/authoring/useAdminAuthoringPage.js')
}

function createLegacyStore(page) {
  return {
    filters: page.searchModel.filters,
    form: page.draftModel.form,
    activeExamCode: computed(() => page.searchModel.activeExamCode),
    hasSelectedExam: computed(() => page.searchModel.hasSelectedExam),
    hasDraftExam: computed(() => page.draftModel.hasDraftExam),
    searchSectionOptions: computed(() => page.searchModel.searchSectionOptions),
    sectionOptions: computed(() => page.draftModel.sectionOptions),
    items: computed(() => page.searchModel.items),
    pointIds: computed(() => page.draftModel.pointIds),
    selectedPointEntries: computed(() => page.draftModel.selectedPointEntries),
    filteredPointSuggestions: computed(() => page.draftModel.filteredPointSuggestions),
    pointSearchQuery: computed({
      get: () => page.draftModel.pointSearchQuery,
      set: (value) => {
        page.draftModel.pointSearchQuery = value
      }
    }),
    identityLocked: computed(() => page.draftModel.identityLocked),
    readinessSummary: computed(() => page.previewModel.readinessSummary),
    previewDirty: computed(() => page.previewModel.previewDirty),
    canPublish: computed(() => page.previewModel.canPublish),
    publishStatusText: computed(() => page.previewModel.publishStatusText),
    publishDisabledReason: computed(() => page.previewModel.publishDisabledReason),
    previewActionLabel: computed(() => page.previewModel.previewActionLabel),
    previewActionDisabled: computed(() => page.previewModel.previewActionDisabled),
    loadQuestionResults: page.searchModel.loadQuestionResults,
    loadExistingByUid: page.searchModel.loadExistingByUid,
    resetForm: page.resetEditorState,
    setDraftExamCode: page.draftModel.setDraftExamCode,
    togglePoint: page.draftModel.togglePoint
  }
}

describe('useAdminAuthoringPage', () => {
  beforeEach(() => {
    routerState.currentRoute.value = { query: { exam: '408' } }
    replaceMock.mockReset()
    searchExistingQuestionsMock.mockReset()
    getAuthoringMetadataMock.mockReset()
    getExistingQuestionDraftMock.mockReset()
    generateGradingRubricDraftMock.mockReset()
    previewQuestionDraftMock.mockReset()
    publishQuestionDraftMock.mockReset()
    saveQuestionMarkdownMock.mockReset()
    uploadQuestionImageMock.mockReset()
    emitQuestionBankUpdateMock.mockReset()
    handleAuthExpiredMock.mockReset()
  })

  it('loads search results and opens existing questions by questionUid', async () => {
    searchExistingQuestionsMock.mockResolvedValue({
      items: [
        {
          questionUid: 'q_admin_authoring_1',
          examCode: '408',
          year: 2025,
          questionId: 8,
          answerType: 'single_choice',
          questionType: 'choice',
          section: 'ds',
          score: 2,
          title: '复杂度判断',
          sourceSummary: { syncStatus: 'synced' },
          relationSummary: { commentCount: 1, tagCount: 2, wrongBookCount: 3, submissionCount: 4 }
        }
      ]
    })
    getExistingQuestionDraftMock.mockResolvedValue({
      message: '题目已载入，可继续编辑。',
      question: {
        questionUid: 'q_admin_authoring_1',
        examCode: '408',
        year: 2025,
        questionId: 8,
        answerType: 'single_choice',
        questionType: 'choice',
        section: 'ds',
        score: 2,
        title: '复杂度判断',
        pointIds: ['408-DS-1-1'],
        options: [
          { key: 'A', text: 'O(1)' },
          { key: 'B', text: 'O(n)' }
        ],
        answer: 'A',
        stem: '请判断时间复杂度。',
        analysis: '先找主导操作。',
        gradingRubric: {},
        gradingRubricDraft: {}
      },
      sourceSummary: {
        loadedFrom: 'markdown',
        syncStatus: 'synced',
        hasMarkdown: true,
        hasDatabase: true
      },
      relationSummary: {
        commentCount: 1,
        tagCount: 2,
        wrongBookCount: 3,
        submissionCount: 4
      }
    })
    getAuthoringMetadataMock.mockResolvedValue({
      items: [
        {
          examCode: '408',
          sectionCode: 'ds',
          code: 'choice',
          label: '选择题',
          allowedAnswerTypes: ['single_choice']
        }
      ]
    })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    store.filters.year = 2025
    store.filters.questionId = 8
    await store.loadQuestionResults()
    await store.loadExistingByUid('q_admin_authoring_1')

    expect(searchExistingQuestionsMock).toHaveBeenCalledWith(
      expect.objectContaining({
        examCode: '408',
        year: 2025,
        questionId: 8
      }),
      'token'
    )
    expect(getExistingQuestionDraftMock).toHaveBeenCalledWith('q_admin_authoring_1', 'token')
    expect(store.identityLocked.value).toBe(true)
    expect(store.form.questionUid).toBe('q_admin_authoring_1')
    expect(store.form.questionId).toBe(8)
    expect(store.readinessSummary.value).toEqual({
      completedCount: 6,
      totalCount: 6,
      summaryText: '已满足发布前检查',
      isComplete: true
    })
    expect(store.canPublish.value).toBe(true)
    expect(store.publishStatusText.value).toBe('已满足发布前检查，可直接发布。')
    expect(store.publishDisabledReason.value).toBe('')
    expect(store.previewActionLabel.value).toBe('生成预览')
    expect(store.previewActionDisabled.value).toBe(false)

    store.form.title = '复杂度判断（已修改）'

    expect(store.previewDirty.value).toBe(true)
    expect(store.previewActionLabel.value).toBe('刷新预览')

    store.resetForm()

    expect(store.identityLocked.value).toBe(false)
    expect(store.form.questionUid).toBe('')
    expect(store.form.questionId).toBe(1)
    expect(store.form.examCode).toBe('408')
  })

  it('builds a compact readiness summary for incomplete drafts', async () => {
    getAuthoringMetadataMock.mockResolvedValue({
      items: [
        {
          examCode: '408',
          sectionCode: 'ds',
          code: 'choice',
          label: '选择题',
          allowedAnswerTypes: ['single_choice']
        }
      ]
    })
    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    expect(store.readinessSummary.value).toEqual({
      completedCount: 0,
      totalCount: 7,
      summaryText: '待补充：基本信息、题型与分值，等 5 项待补充',
      isComplete: false
    })
    expect(store.canPublish.value).toBe(false)
    expect(store.publishStatusText.value).toBe('待补充：基本信息、题型与分值，等 5 项待补充')
    expect(store.publishDisabledReason.value).toBe('待补充：基本信息、题型与分值，等 5 项待补充')
  })

  it('keeps knowledge point search and selected tags in sync with pointIdsText', async () => {
    getAuthoringMetadataMock.mockResolvedValue({
      items: [
        {
          examCode: '408',
          sectionCode: 'ds',
          code: 'choice',
          label: '选择题',
          allowedAnswerTypes: ['single_choice']
        }
      ]
    })
    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    store.togglePoint('408-DS-1-1')
    store.pointSearchQuery.value = '复杂度'

    expect(store.form.pointIdsText).toBe('408-DS-1-1')
    expect(store.selectedPointEntries.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '408-DS-1-1',
          name: '算法复杂度分析'
        })
      ])
    )
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '408-DS-1-1'
        })
      ])
    )
  })

  it('allows new drafts to change editor exam without changing search exam state', async () => {
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    store.setDraftExamCode('396')

    expect(store.identityLocked.value).toBe(false)
    expect(store.activeExamCode.value).toBe('408')
    expect(store.form.examCode).toBe('396')
    expect(store.hasSelectedExam.value).toBe(true)
    expect(store.hasDraftExam.value).toBe(true)
    expect(store.searchSectionOptions.value).toEqual(getSectionOptions('408'))
    expect(store.sectionOptions.value).toEqual(getSectionOptions('396'))
  })

  it('starts with no editable content when neither search exam nor draft exam is selected', async () => {
    routerState.currentRoute.value = { query: {} }
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    expect(store.hasSelectedExam.value).toBe(false)
    expect(store.hasDraftExam.value).toBe(false)
    expect(store.form.examCode).toBe('')
    expect(store.previewActionDisabled.value).toBe(true)
    expect(store.publishDisabledReason.value).toBe('请选择考试')
  })

  it('supports 333 section options and starter taxonomy suggestions', async () => {
    routerState.currentRoute.value = { query: { exam: '333' } }
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    expect(store.form.examCode).toBe('333')
    expect(store.sectionOptions.value.map((item) => item.value)).toEqual([
      'principles',
      'cn_history',
      'foreign_history',
      'psychology'
    ])

    store.form.section = 'principles'
    store.togglePoint('333-EP-4-1')
    store.pointSearchQuery.value = '教学'

    expect(store.selectedPointEntries.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '333-EP-4-1',
          name: '教学过程与教学原则'
        })
      ])
    )
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '333-EP-4-1'
        })
      ])
    )
  })

  it('supports 396 section options and taxonomy suggestions for math logic and writing', async () => {
    routerState.currentRoute.value = { query: { exam: '396' } }
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    expect(store.form.examCode).toBe('396')
    expect(store.sectionOptions.value.map((item) => item.value)).toEqual(['math', 'logic', 'writing'])

    store.form.section = 'math'
    store.pointSearchQuery.value = '函数'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '396-MATH-1-1',
          name: '函数值与代入计算'
        })
      ])
    )

    store.form.section = 'logic'
    store.pointSearchQuery.value = '错误'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '396-LOGIC-2-2',
          name: '论证错误识别'
        })
      ])
    )

    store.form.section = 'writing'
    store.togglePoint('396-WR-1-1')
    store.pointSearchQuery.value = '论说文'
    expect(store.selectedPointEntries.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '396-WR-1-1',
          name: '论说文审题与结构'
        })
      ])
    )
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '396-WR-1-1'
        })
      ])
    )
  })

  it('keeps 396 and 199 taxonomy suggestions isolated by exam code', async () => {
    routerState.currentRoute.value = { query: { exam: '396' } }
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    store.form.section = 'math'
    store.pointSearchQuery.value = '函数'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '396-MATH-1-1'
        })
      ])
    )

    store.setDraftExamCode('199')
    store.form.section = 'math'
    store.pointSearchQuery.value = '函数'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '199-MATH-1-1'
        })
      ])
    )
  })

  it('supports 301 section options and taxonomy suggestions for advanced math, linear algebra and probability', async () => {
    routerState.currentRoute.value = { query: { exam: '301' } }
    getAuthoringMetadataMock.mockResolvedValue({ items: [] })

    const { useAdminAuthoringPage } = await loadStoreModule()
    const store = createLegacyStore(useAdminAuthoringPage())

    expect(store.form.examCode).toBe('301')
    expect(store.sectionOptions.value.map((item) => item.value)).toEqual([
      'advanced_math',
      'linear_algebra',
      'probability'
    ])

    store.form.section = 'advanced_math'
    store.pointSearchQuery.value = '极限'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '301-AM-1-1',
          name: '函数极限与连续'
        })
      ])
    )

    store.form.section = 'linear_algebra'
    store.pointSearchQuery.value = '特征值'
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '301-LA-4-1',
          name: '特征值、特征向量与二次型'
        })
      ])
    )

    store.form.section = 'probability'
    store.togglePoint('301-PR-3-1')
    store.pointSearchQuery.value = '数字特征'
    expect(store.selectedPointEntries.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '301-PR-3-1',
          name: '数字特征'
        })
      ])
    )
    expect(store.filteredPointSuggestions.value).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          id: '301-PR-3-1'
        })
      ])
    )
  })

  it('keeps 301 302 and 303 taxonomy suggestions isolated by exam code', async () => {
    const cases = [
      { examCode: '301', expectedId: '301-AM-1-1' },
      { examCode: '302', expectedId: '302-AM-1-1' },
      { examCode: '303', expectedId: '303-AM-1-1' }
    ]

    for (const { examCode, expectedId } of cases) {
      routerState.currentRoute.value = { query: { exam: examCode } }
      getAuthoringMetadataMock.mockResolvedValue({ items: [] })

      const { useAdminAuthoringPage } = await loadStoreModule()
      const store = createLegacyStore(useAdminAuthoringPage())

      store.form.section = 'advanced_math'
      store.pointSearchQuery.value = '极限'

      expect(store.filteredPointSuggestions.value).toEqual(
        expect.arrayContaining([
          expect.objectContaining({
            id: expectedId
          })
        ])
      )
    }
  })
})
