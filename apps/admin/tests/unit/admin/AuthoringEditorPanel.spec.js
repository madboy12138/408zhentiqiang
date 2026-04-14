import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, nextTick, reactive } from 'vue'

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

function createGroupedModels({ initialFocusSection = '', initialSubQuestionText = '', props = {} } = {}) {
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
    examRequiredMessage: '请选择考试',
    uploadingImage: false,
    loadingAction: '',
    generatingRubric: false,
    errorText: '',
    successText: '',
    canPublish: true,
    publishStatusText: '可发布',
    publishDisabledReason: '',
    answerTypeLabel: (value) => value,
    questionTypeLabel: (_examCode, value) => value,
    sectionLabel: (_examCode, value) => value,
    gradingRubricWarnings: [],
    gradingRubricDebug: null,
    gradingRubricReviewWarnings: [],
    togglePoint: () => {},
    ensureAnswerStillValid: () => {},
    addOption: () => {},
    removeOption: () => {},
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

  const draftModel = reactive({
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
  })

  const previewModel = reactive({
    loadingAction: legacy.loadingAction,
    errorText: legacy.errorText,
    successText: legacy.successText,
    canPublish: legacy.canPublish,
    publishStatusText: legacy.publishStatusText,
    publishDisabledReason: legacy.publishDisabledReason,
    runAction: legacy.runAction
  })

  const rubricModel = reactive({
    generatingRubric: legacy.generatingRubric,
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
  })

  const mediaModel = reactive({
    uploadingImage: legacy.uploadingImage,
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
  })

  const editorModel = reactive({
    focusSection: initialFocusSection,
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

  return {
    draftModel,
    previewModel,
    rubricModel,
    mediaModel,
    editorModel,
    changeExam: legacy.changeExam
  }
}

function mountEditorPanel(options = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const models = createGroupedModels(options)

  const root = {
    setup() {
      return () =>
        h('div', [
          h(AuthoringEditorPanel, {
            draftModel: models.draftModel,
            previewModel: models.previewModel,
            rubricModel: models.rubricModel,
            mediaModel: models.mediaModel,
            editorModel: models.editorModel,
            changeExam: models.changeExam
          }),
          h('output', { class: 'focus-section-value' }, models.editorModel.focusSection)
        ])
    }
  }

  const app = createApp(root)
  app.mount(container)
  const keydownHandler = (event) => {
    if (event.key === 'Escape' && models.editorModel.isFocusMode) {
      models.editorModel.clearFocusSection()
    }
  }
  window.addEventListener('keydown', keydownHandler)

  return {
    app,
    container,
    unmount() {
      window.removeEventListener('keydown', keydownHandler)
      app.unmount()
      container.remove()
    }
  }
}

async function settleLeaveTransition() {
  await new Promise((resolve) => window.setTimeout(resolve, 320))
  await nextTick()
}

describe('AuthoringEditorPanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders focus actions for stem and analysis sections', () => {
    const view = mountEditorPanel()

    expect(view.container.textContent).toContain('专注编辑题干')
    expect(view.container.textContent).toContain('专注编辑解析')

    view.unmount()
  })

  it('marks blank choice-mode textareas with the compact empty class', () => {
    const view = mountEditorPanel({
      props: {
        form: createForm({
          stem: '   ',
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
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.classList.contains('textarea-empty')).toBe(true)
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.classList.contains('textarea-empty')).toBe(true)
    expect(view.container.querySelector('[placeholder="例如：DS-1-1, DS-5-5"]')?.classList.contains('textarea-empty')).toBe(true)

    view.unmount()
  })

  it('marks blank subjective helper textareas with the compact empty class', () => {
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

    expect(
      view.container
        .querySelector('[placeholder="通常无需预先填写。AI 生成评分依据时会根据完整题干自动拆出全部小问；这里只用于生成后人工微调。"]')
        ?.classList.contains('textarea-empty')
    ).toBe(true)

    view.unmount()
  })

  it('does not mark filled textareas with the compact empty class', () => {
    const view = mountEditorPanel({
      props: {
        form: createForm({
          pointIdsText: 'DS-1-1'
        })
      }
    })

    expect(view.container.querySelector('[placeholder="请输入题干"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="请输入解析内容"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="请输入选项 A"]')?.classList.contains('textarea-empty')).toBe(false)
    expect(view.container.querySelector('[placeholder="例如：DS-1-1, DS-5-5"]')?.classList.contains('textarea-empty')).toBe(false)

    view.unmount()
  })

  it('renders essay rubric controls without generic rubric add actions', () => {
    const view = mountEditorPanel({
      props: {
        isChoice: false,
        questionTypeOptions: [{ value: 'essay', label: '写作题' }],
        answerTypeOptions: [{ value: 'structured_text', label: '结构化文本' }],
        sectionOptions: [{ value: 'writing', label: '写作' }],
        form: createForm({
          examCode: '396',
          section: 'writing',
          questionType: 'essay',
          answerType: 'structured_text',
          answer: '',
          stem: '请围绕效率与公平写作。',
          analysis: '关注立意、结构和论证。'
        })
      }
    })

    expect(view.container.textContent).toContain('写作评分提示')
    expect(view.container.textContent).toContain('预期结构')
    expect(view.container.textContent).not.toContain('新增结果型评分小项')
    expect(view.container.textContent).not.toContain('新增说理型评分小项')

    view.unmount()
  })

  it('enters stem focus mode and hides unrelated sections', async () => {
    const view = mountEditorPanel()

    const stemButton = Array.from(view.container.querySelectorAll('button')).find((button) => button.textContent?.includes('专注编辑题干'))
    stemButton?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()
    await settleLeaveTransition()

    expect(view.container.querySelector('.focus-section-value')?.textContent).toBe('stem')
    expect(getComputedStyle(view.container.querySelector('[data-section="stem"]')).display).not.toBe('none')
    expect(getComputedStyle(view.container.querySelector('[data-section="analysis"]')).display).toBe('none')
    expect(getComputedStyle(view.container.querySelector('[data-section="options"]')).display).toBe('none')
    expect(getComputedStyle(view.container.querySelector('[data-section="points"]')).display).toBe('none')
    expect(view.container.textContent).toContain('退出题干专注')

    view.unmount()
  })

  it('allows exiting focus mode from the action button', async () => {
    const view = mountEditorPanel({ initialFocusSection: 'analysis' })

    const exitButton = Array.from(view.container.querySelectorAll('button')).find((button) => button.textContent?.includes('退出解析专注'))
    exitButton?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()

    expect(view.container.querySelector('.focus-section-value')?.textContent).toBe('')
    expect(getComputedStyle(view.container.querySelector('[data-section="analysis"]')).display).not.toBe('none')
    expect(getComputedStyle(view.container.querySelector('[data-section="options"]')).display).not.toBe('none')

    view.unmount()
  })

  it('clears focus mode on Escape', async () => {
    const view = mountEditorPanel({ initialFocusSection: 'stem' })

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await nextTick()

    expect(view.container.querySelector('.focus-section-value')?.textContent).toBe('')

    view.unmount()
  })
})
