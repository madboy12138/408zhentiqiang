import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, reactive } from 'vue'

import AuthoringPreviewPanel from '../../../src/admin/components/authoring/AuthoringPreviewPanel.vue'

function createPreviewQuestion(overrides = {}) {
  return {
    examCode: '408',
    title: '复杂度判断',
    year: 2026,
    questionId: 43,
    section: 'ds',
    answerType: 'single_choice',
    questionType: 'choice',
    score: 2,
    pointIds: ['DS-1-1'],
    stem: '请判断时间复杂度。',
    analysis: '先找主导操作。',
    options: [
      { key: 'A', text: 'O(1)' },
      { key: 'B', text: 'O(n)' }
    ],
    answer: 'A',
    subQuestions: [],
    gradingRubric: {},
    gradingRubricDraft: {},
    ...overrides
  }
}

function mountPreviewPanel(props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const previewModel = reactive({
    previewQuestion: null,
    markdownOutput: '',
    previewDirty: false,
    copySuccess: '',
    readinessSummary: {
      completedCount: 0,
      totalCount: 5,
      summaryText: '待补充：基本信息、知识点，等 3 项待补充',
      isComplete: false
    },
    copyMarkdown: vi.fn(),
    runPreviewAction: vi.fn(),
    previewActionLabel: '生成预览',
    previewActionDisabled: false,
    ...props.previewModel
  })

  const draftModel = reactive({
    sectionLabel: (_examCode, section) => section,
    answerTypeLabel: (answerType) => answerType,
    questionTypeLabel: (_examCode, questionType) => questionType,
    ...props.draftModel
  })

  const app = createApp(AuthoringPreviewPanel, {
    previewModel,
    draftModel,
    renderMarkdown: props.renderMarkdown || ((source) => `<p>${source}</p>`)
  })

  app.mount(container)

  return {
    app,
    container,
    unmount() {
      app.unmount()
      container.remove()
    }
  }
}

describe('AuthoringPreviewPanel', () => {
  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('renders a compact readiness summary', () => {
    const view = mountPreviewPanel({
      previewModel: {
        readinessSummary: {
          completedCount: 2,
          totalCount: 5,
          summaryText: '待补充：题干、解析，等 1 项待补充',
          isComplete: false
        }
      }
    })

    expect(view.container.querySelector('.preview-summary')?.textContent).toContain('2/5')
    expect(view.container.querySelector('.preview-summary')?.textContent).toContain('待补充：题干、解析，等 1 项待补充')

    view.unmount()
  })

  it('renders preview actions in the preview card header area', async () => {
    const runPreviewAction = vi.fn()
    const view = mountPreviewPanel({
      previewModel: {
        previewQuestion: createPreviewQuestion(),
        runPreviewAction,
        previewActionLabel: '刷新预览',
        previewDirty: true
      }
    })

    const previewActionButton = Array.from(view.container.querySelectorAll('button')).find((button) => button.textContent?.includes('刷新预览'))
    expect(previewActionButton).toBeTruthy()

    previewActionButton?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()

    expect(runPreviewAction).toHaveBeenCalledTimes(1)

    view.unmount()
  })

  it('keeps feedback visible and switches between preview and export tabs', async () => {
    const copyMarkdown = vi.fn()
    const runPreviewAction = vi.fn()
    const view = mountPreviewPanel({
      previewModel: {
        previewQuestion: createPreviewQuestion(),
        markdownOutput: '# markdown export',
        previewDirty: true,
        copySuccess: '导出内容已复制到剪贴板',
        readinessSummary: {
          completedCount: 5,
          totalCount: 5,
          summaryText: '已满足发布前检查',
          isComplete: true
        },
        copyMarkdown,
        runPreviewAction,
        previewActionLabel: '刷新预览'
      }
    })

    expect(view.container.textContent).toContain('导出内容已复制到剪贴板')
    expect(view.container.textContent).toContain('内容已更新，右侧预览尚未刷新，请重新生成预览。')
    expect(view.container.querySelector('.tab-btn.active')?.textContent).toContain('预览')
    expect(view.container.querySelector('.preview-block h3')?.textContent).toContain('复杂度判断')
    expect(view.container.querySelector('.preview-paper-frame')).toBeTruthy()
    expect(view.container.textContent).toContain('刷新预览')

    view.container.querySelectorAll('.tab-btn')[1].dispatchEvent(new MouseEvent('click', { bubbles: true }))
    await nextTick()

    expect(view.container.querySelector('.tab-btn.active')?.textContent).toContain('导出')
    expect(view.container.querySelector('pre')?.textContent).toContain('# markdown export')
    expect(view.container.textContent).toContain('复制导出内容')

    view.unmount()
  })

  it('renders essay rubric summary with dimensions and extension counts', () => {
    const view = mountPreviewPanel({
      previewModel: {
        previewQuestion: createPreviewQuestion({
          examCode: '396',
          questionType: 'essay',
          answerType: 'structured_text',
          options: [],
          answer: '',
          subQuestions: [{ id: 1, stem: '完成写作' }],
          gradingRubricDraft: {
            totalScore: 20,
            subQuestions: [
              { label: '审题立意', maxScore: 5, prompt: '观点明确' },
              { label: '结构组织', maxScore: 5, prompt: '结构完整' },
              { label: '论证内容', maxScore: 6, prompt: '论证充分' },
              { label: '语言表达', maxScore: 4, prompt: '表达通顺' }
            ],
            extension: {
              dimensions: [
                { key: 'task_response', label: '审题立意', maxScore: 5 },
                { key: 'organization', label: '结构组织', maxScore: 5 },
                { key: 'argumentation', label: '论证内容', maxScore: 6 },
                { key: 'language', label: '语言表达', maxScore: 4 }
              ],
              styleNotes: ['优先判断是否跑题'],
              outline: {
                expectedSections: ['开头', '主体', '结尾']
              }
            }
          }
        })
      }
    })

    expect(view.container.textContent).toContain('4 个评分维度')
    expect(view.container.textContent).toContain('审题立意 · 5 分 · 观点明确')
    expect(view.container.textContent).toContain('styleNotes 1 条')
    expect(view.container.textContent).toContain('outline 3 项')

    view.unmount()
  })

  it('renders blank formula answers from rubric extensions', () => {
    const view = mountPreviewPanel({
      previewModel: {
        previewQuestion: createPreviewQuestion({
          examCode: '301',
          questionType: 'blank',
          answerType: 'formula_text',
          options: [],
          answer: '',
          gradingRubric: {
            templateKey: 'blank_formula_rubric',
            extension: {
              correctAnswer: '\\frac{1}{2}',
              acceptedAliases: ['0.5'],
              gradingNotes: '只做规则判分。'
            }
          },
          gradingRubricDraft: {
            templateKey: 'blank_formula_rubric',
            extension: {
              correctAnswer: '\\frac{1}{2}',
              acceptedAliases: ['0.50'],
              gradingNotes: '草稿说明。'
            }
          }
        })
      }
    })

    expect(view.container.textContent).toContain('填空判分配置')
    expect(view.container.textContent).toContain('正式版')
    expect(view.container.textContent).toContain('草稿')
    expect(view.container.textContent).toContain('只做规则判分。')
    expect(view.container.textContent).toContain('草稿说明。')

    view.unmount()
  })
})
