import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

vi.mock('vue-router', () => ({
  useRoute: () => ({
    query: {
      exam: '408',
      year: '2025'
    }
  })
}))

async function mountView(ViewComponent, props = {}) {
  const container = document.createElement('div')
  document.body.appendChild(container)

  const errorHandler = vi.fn((error) => {
    throw error
  })

  const app = createApp(ViewComponent, props)
  app.config.errorHandler = errorHandler
  app.mount(container)
  await nextTick()

  return { app, container, errorHandler }
}

function createExamResultPageMock(overrides = {}) {
  const result = overrides.result || {
    session: {
      id: 102,
      year: 2025,
      resultState: 'grading_failed',
      objectiveScore: 32,
      objectiveTotalScore: 40,
      usedMinutes: 168,
      subjectiveAwardedScore: 24,
      subjectiveTotalScore: 40
    },
    summary: {
      objectiveAccuracy: 80
    },
    sections: [],
    objectiveItems: [],
    subjectiveItems: []
  }

  return {
    loading: ref(false),
    errorText: ref(''),
    result: ref(result),
    heroState: ref({
      eyebrow: '2025 年真题模考',
      kicker: '主观题未出齐',
      mode: 'failed',
      status: '已完成 1 题',
      title: '结果未齐',
      description: '先看已出分。'
    }),
    heroMeta: ref([]),
    pageHeroMode: ref('failed'),
    hasAnyAnswer: ref(true),
    ringDisplay: ref(null),
    objectiveRatio: ref(80),
    subjectiveOverviewText: ref('已出 1 题，1 题未完成。'),
    durationSummaryText: ref('用时 168 分钟，标准 180 分钟。'),
    subjectCards: ref([]),
    objectiveResultCells: ref(overrides.objectiveResultCells || []),
    shouldShowSecondaryReviewEntry: ref(false),
    objectiveLegendItems: overrides.objectiveLegendItems || [],
    subjectiveHeatmapCards: ref(
      overrides.subjectiveHeatmapCards || [
        {
          questionUid: 'subjective-1',
          questionId: 1,
          year: 2025,
          summary: '作文题 OCR 失败',
          subjectBadge: '主观题',
          tone: 'subjective-failed',
          variant: 'failed',
          statusText: '未出分',
          diagnosisTag: '先回看',
          diagnosisTone: 'danger',
          archiveSummary: '作文题 OCR 失败',
          canRetryOcr: true,
          subjectiveAnswerMode: 'image',
          subjectiveOcrStatus: 'failed'
        }
      ]
    ),
    retryOcrErrorText: overrides.retryOcrErrorText || ref(''),
    retrySubjectiveOcr: overrides.retrySubjectiveOcr || vi.fn(),
    isRetryingSubjectiveOcr: overrides.isRetryingSubjectiveOcr || ((questionUid) => questionUid === 'subjective-1'),
    startReview: vi.fn(),
    goBackToMockExam: vi.fn(),
    loadResult: vi.fn()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
  vi.resetModules()
  vi.doUnmock('../../../src/composables/pages/useExamResultPage.js')
})

describe('ExamResultView OCR retry', () => {
  it('shows the retry button on failed subjective cards and calls retrySubjectiveOcr(item)', async () => {
    const retrySubjectiveOcr = vi.fn()

    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return createExamResultPageMock({
          retrySubjectiveOcr,
          isRetryingSubjectiveOcr: () => false
        })
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('主观题')
    expect(container.textContent).toContain('未出分')
    expect(container.textContent).toContain('重新识别')

    const retryButton = container.querySelector('.retry-ocr-btn')
    expect(retryButton).not.toBeNull()
    expect(retryButton?.textContent).toBe('重新识别')

    await retryButton?.click()
    expect(retrySubjectiveOcr).toHaveBeenCalledTimes(1)
    expect(retrySubjectiveOcr).toHaveBeenCalledWith(
      expect.objectContaining({
        questionUid: 'subjective-1',
        canRetryOcr: true
      })
    )

    app.unmount()
  })

  it('renders objective legend chips with matching outcome classes', async () => {
    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return createExamResultPageMock({
          objectiveLegendItems: [
            { tone: 'correct', label: '正确' },
            { tone: 'wrong', label: '错误' },
            { tone: 'unanswered', label: '未作答' }
          ],
          objectiveResultCells: [
            { questionUid: 'o-1', questionId: 1, year: 2025, description: '答对', tone: 'correct' },
            { questionUid: 'o-2', questionId: 2, year: 2025, description: '答错', tone: 'wrong' },
            { questionUid: 'o-3', questionId: 3, year: 2025, description: '未作答', tone: 'unanswered' }
          ]
        })
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    const legendChips = Array.from(container.querySelectorAll('.heatmap-legend .legend-chip'))
    expect(legendChips).toHaveLength(3)
    expect(legendChips.map((chip) => chip.textContent?.trim())).toEqual(['正确', '错误', '未作答'])
    expect(legendChips[0]?.className).toContain('correct')
    expect(legendChips[1]?.className).toContain('wrong')
    expect(legendChips[2]?.className).toContain('unanswered')

    app.unmount()
  })

  it('shows 识别中... while a subjective OCR retry is in progress', async () => {
    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return createExamResultPageMock({
          isRetryingSubjectiveOcr: (questionUid) => questionUid === 'subjective-1'
        })
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    const retryButton = container.querySelector('.retry-ocr-btn')
    expect(retryButton?.textContent).toBe('识别中...')
    expect(retryButton?.hasAttribute('disabled')).toBe(true)

    app.unmount()
  })

  it('keeps only the numeric question pill on subjective cards', async () => {
    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return createExamResultPageMock({
          subjectiveHeatmapCards: [
            {
              questionUid: 'subjective-3',
              questionId: 15,
              year: 2025,
              summary: '已出分',
              subjectBadge: '高等数学',
              tone: 'subjective-mid',
              variant: 'graded',
              statusText: '0/10',
              diagnosisTag: '未作答',
              diagnosisTone: 'danger',
              archiveSummary: '未作答',
              canRetryOcr: false,
              subjectiveAnswerMode: 'text',
              subjectiveOcrStatus: 'completed'
            }
          ]
        })
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.querySelector('.archive-question-pill')?.textContent?.trim()).toBe('15')
    expect(container.textContent).not.toContain('第 15 题')
    expect(container.querySelector('.archive-summary')).toBeNull()

    app.unmount()
  })

  it('renders retryOcrErrorText and hides the retry button when canRetryOcr is false', async () => {
    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return createExamResultPageMock({
          retryOcrErrorText: ref('重新识别失败，请重试'),
          subjectiveHeatmapCards: [
            {
              questionUid: 'subjective-2',
              questionId: 2,
              year: 2025,
              summary: '非图片作答',
              subjectBadge: '主观题',
              tone: 'subjective-failed',
              variant: 'failed',
              statusText: '未出分',
              diagnosisTag: '先回看',
              diagnosisTone: 'danger',
              archiveSummary: '非图片作答',
              canRetryOcr: false,
              subjectiveAnswerMode: 'text',
              subjectiveOcrStatus: 'failed'
            }
          ]
        })
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('重新识别失败，请重试')
    expect(container.querySelector('.error-text')?.textContent).toBe('重新识别失败，请重试')
    expect(container.querySelector('.retry-ocr-btn')).toBeNull()

    app.unmount()
  })
})
