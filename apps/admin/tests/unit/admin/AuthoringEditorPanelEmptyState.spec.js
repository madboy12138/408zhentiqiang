import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, ref } from 'vue'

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

function mountEditorPanel({ initialSubQuestionText = '', props = {} } = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const root = {
    setup() {
      const subQuestionText = ref(initialSubQuestionText)
      const defaultProps = {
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

      return () =>
        h(AuthoringEditorPanel, {
          ...defaultProps,
          subQuestionText: subQuestionText.value,
          'onUpdate:subQuestionText': (value) => {
            subQuestionText.value = value
          }
        })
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
