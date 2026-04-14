import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, reactive } from 'vue'

import AuthoringEditorPanel from '../../../src/admin/components/authoring/AuthoringEditorPanel.vue'

function createForm(overrides = {}) {
  return {
    examCode: '408',
    year: 2026,
    questionId: 43,
    section: 'ds',
    questionType: 'choice',
    answerType: 'single_choice',
    score: 2,
    title: '复杂度判断',
    stem: '请判断时间复杂度。',
    analysis: '先找主导操作。',
    answer: 'A',
    overwrite: true,
    pointIdsText: '',
    gradingRubric: {},
    gradingRubricDraft: {},
    ...overrides
  }
}

function createGroupedModels({ initialSubQuestionText = '', props = {} } = {}) {
  const legacy = {
    form: createForm(),
    options: [
      { key: 'A', text: 'O(1)' },
      { key: 'B', text: 'O(n)' }
    ],
    examOptions: [{ value: '408', label: '408 统考' }],
    pointSuggestions: [],
    selectedPointEntries: [],
    filteredPointSuggestions: [],
    pointIds: [],
    sectionOptions: [{ value: 'ds', label: '数据结构' }],
    questionTypeOptions: [{ value: 'choice', label: '选择题' }],
    answerTypeOptions: [{ value: 'single_choice', label: '单选' }],
    isChoice: true,
    availableAnswerKeys: ['A', 'B'],
    maxChoiceOptions: 6,
    identityLocked: false,
    hasValidExam: true,
    answerTypeLabel: (value) => value,
    questionTypeLabel: (_examCode, value) => value,
    sectionLabel: (_examCode, value) => value,
    gradingRubricWarnings: [],
    gradingRubricDebug: null,
    gradingRubricReviewWarnings: [],
    ensureAnswerStillValid: () => {},
    addOption: () => {},
    removeOption: () => {},
    togglePoint: () => {},
    openStemImagePicker: () => {},
    openOptionImagePicker: () => {},
    handleStemImageSelected: () => {},
    rememberStemSelection: () => {},
    rememberAnalysisSelection: () => {},
    handleStemPaste: () => {},
    handleAnalysisPaste: () => {},
    handleOptionPaste: () => {},
    setStemImageInputRef: () => {},
    setStemTextareaRef: () => {},
    setAnalysisTextareaRef: () => {},
    generateGradingRubric: () => {},
    publishGradingRubricDraft: () => {},
    changeExam: () => {},
    runAction: () => {},
    ...props
  }

  return {
    draftModel: reactive({
      form: legacy.form,
      options: legacy.options,
      examOptions: legacy.examOptions,
      pointSuggestions: legacy.pointSuggestions,
      selectedPointEntries: legacy.selectedPointEntries,
      filteredPointSuggestions: legacy.filteredPointSuggestions,
      pointIds: legacy.pointIds,
      sectionOptions: legacy.sectionOptions,
      questionTypeOptions: legacy.questionTypeOptions,
      answerTypeOptions: legacy.answerTypeOptions,
      isChoice: legacy.isChoice,
      availableAnswerKeys: legacy.availableAnswerKeys,
      MAX_CHOICE_OPTIONS: legacy.maxChoiceOptions,
      identityLocked: legacy.identityLocked,
      hasDraftExam: legacy.hasValidExam,
      questionTypeLabel: legacy.questionTypeLabel,
      sectionLabel: legacy.sectionLabel,
      answerTypeLabel: legacy.answerTypeLabel,
      ensureAnswerStillValid: legacy.ensureAnswerStillValid,
      addOption: legacy.addOption,
      removeOption: legacy.removeOption,
      togglePoint: legacy.togglePoint,
      subQuestionText: initialSubQuestionText,
      pointSearchQuery: ''
    }),
    previewModel: reactive({
      loadingAction: '',
      errorText: '',
      successText: '',
      canPublish: true,
      publishStatusText: '可发布',
      publishDisabledReason: '',
      runAction: legacy.runAction
    }),
    rubricModel: reactive({
      generatingRubric: false,
      gradingRubricDebug: legacy.gradingRubricDebug,
      gradingRubricReviewWarnings: legacy.gradingRubricReviewWarnings,
      gradingRubricWarnings: legacy.gradingRubricWarnings,
      publishedRubric: legacy.form.gradingRubric,
      draftRubric: legacy.form.gradingRubricDraft,
      publishedSummary: { status: 'published', hasContent: false, subQuestionCount: 0, totalScore: 0 },
      draftSummary: { status: 'draft', hasContent: false, subQuestionCount: 0, totalScore: 0 },
      draftCompletenessWarnings: [],
      isEssayMode: legacy.form.questionType === 'essay',
      hasPublishedContent: false,
      hasDraftContent: false,
      formatStatus: () => '未生成',
      formatDebug: (value) => JSON.stringify(value, null, 2),
      joinLineValues: (values) => (Array.isArray(values) ? values.join('\n') : ''),
      setEssayTextList: () => {},
      setEssayExpectedSections: () => {},
      setAliasList: () => {},
      setIndexList: () => {},
      syncDraftTotalScore: () => {},
      addRubricSubQuestion: () => {},
      removeRubricSubQuestion: () => {},
      addScoringPoint: () => {},
      removeScoringPoint: () => {},
      generateGradingRubric: legacy.generateGradingRubric,
      publishGradingRubricDraft: legacy.publishGradingRubricDraft
    }),
    mediaModel: reactive({
      uploadingImage: false,
      openStemImagePicker: legacy.openStemImagePicker,
      openOptionImagePicker: legacy.openOptionImagePicker,
      handleStemImageSelected: legacy.handleStemImageSelected,
      rememberStemSelection: legacy.rememberStemSelection,
      rememberAnalysisSelection: legacy.rememberAnalysisSelection,
      handleStemPaste: legacy.handleStemPaste,
      handleAnalysisPaste: legacy.handleAnalysisPaste,
      handleOptionPaste: legacy.handleOptionPaste,
      setStemImageInputRef: legacy.setStemImageInputRef,
      setStemTextareaRef: legacy.setStemTextareaRef,
      setAnalysisTextareaRef: legacy.setAnalysisTextareaRef
    }),
    editorModel: (() => {
      const editorModel = reactive({
        focusSection: '',
        pointPickerOpen: false,
        get isFocusMode() {
          return this.focusSection === 'stem' || this.focusSection === 'analysis'
        },
      markdownActions: [],
      imageActionPaths: [],
      isBlankField: (value) => String(value ?? '').trim().length === 0,
      bindStemTextareaRef: () => {},
      bindAnalysisTextareaRef: () => {},
      setOptionTextareaRef: () => {},
      applyToolbarToBody: () => {},
      applyToolbarToOption: () => {},
      openBodyImagePicker: () => {},
      openOptionImage: () => {},
        handlePointPickerBlur() {
          editorModel.pointPickerOpen = false
        },
        isSectionFocused(section) {
          return editorModel.focusSection === section
        },
        clearFocusSection() {
          editorModel.focusSection = ''
        },
        toggleFocusSection(section) {
          editorModel.focusSection = editorModel.focusSection === section ? '' : section
        }
      })
      return editorModel
    })(),
    changeExam: legacy.changeExam
  }
}

function mountEditorPanel(options = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const models = createGroupedModels(options)

  const root = {
    setup() {
      return () => h(AuthoringEditorPanel, models)
    }
  }

  const app = createApp(root)
  app.mount(container)

  return {
    container,
    unmount() {
      app.unmount()
      container.remove()
    }
  }
}

describe('AuthoringEditorPanel empty state', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('uses compact rows and the empty class for blank choice fields', () => {
    const view = mountEditorPanel({
      props: {
        form: createForm({
          stem: '  ',
          analysis: '',
          pointIdsText: ''
        }),
        options: [
          { key: 'A', text: '' },
          { key: 'B', text: '  ' }
        ]
      }
    })

    expect(view.container.querySelector('[placeholder="请输入题干"]')?.classList.contains('textarea-empty')).toBe(true)
    expect(view.container.querySelector('[placeholder="请输入题干"]')?.getAttribute('rows')).toBe('4')
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.classList.contains('textarea-empty')).toBe(true)
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.getAttribute('rows')).toBe('4')
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.classList.contains('textarea-empty')).toBe(true)
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.getAttribute('rows')).toBe('2')
    expect(view.container.querySelector('[placeholder="例如：DS-1-1, DS-5-5"]')?.classList.contains('textarea-empty')).toBe(true)

    view.unmount()
  })

  it('uses compact rows for blank subjective helper fields', () => {
    const view = mountEditorPanel({
      initialSubQuestionText: '   ',
      props: {
        isChoice: false,
        availableAnswerKeys: [],
        form: createForm({
          questionType: 'subjective',
          answerType: 'structured_text',
          answer: '',
          stem: '',
          analysis: ''
        })
      }
    })

    const helper = view.container.querySelector(
      '[placeholder="通常无需预先填写。AI 生成评分依据时会根据完整题干自动拆出全部小问；这里只用于生成后人工微调。"]'
    )

    expect(helper?.classList.contains('textarea-empty')).toBe(true)
    expect(helper?.getAttribute('rows')).toBe('3')

    view.unmount()
  })

  it('keeps filled fields out of the compact empty state', () => {
    const view = mountEditorPanel({
      props: {
        form: createForm({
          pointIdsText: 'DS-1-1'
        })
      }
    })

    expect(view.container.querySelector('[placeholder="请输入题干"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="请输入题干"]')?.getAttribute('rows')).toBe('10')
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.getAttribute('rows')).toBe('8')
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.getAttribute('rows')).toBe('4')
    expect(view.container.querySelector('[placeholder="例如：DS-1-1, DS-5-5"]')?.classList.contains('textarea-empty')).toBe(false)

    view.unmount()
  })
})
