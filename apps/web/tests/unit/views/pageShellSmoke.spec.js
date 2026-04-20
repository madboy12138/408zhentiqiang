import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, markRaw, nextTick, ref } from 'vue'

vi.mock('vue-router', () => ({
  useRoute: () => ({
    query: {
      exam: '408',
      year: '2025'
    }
  }),
  useRouter: () => ({
    push: vi.fn()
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

afterEach(() => {
  document.body.innerHTML = ''
  vi.resetModules()
  vi.doUnmock('../../../src/composables/pages/useExamResultPage.js')
  vi.doUnmock('../../../src/composables/pages/useExamReviewPage.js')
  vi.doUnmock('../../../src/composables/pages/useMockExamPage.js')
})

describe('route page smoke', () => {
  it('renders ExamResultView without runtime binding errors', async () => {
    vi.doMock('../../../src/composables/pages/useExamResultPage.js', () => ({
      useExamResultPage() {
        return {
          loading: ref(false),
          errorText: ref(''),
          result: ref({
            session: {
              id: 102,
              year: 2025,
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
          }),
          heroState: ref({
            eyebrow: '2025 年真题模考',
            kicker: '成绩已出',
            mode: 'graded',
            status: '已出分',
            title: '总分',
            score: '56',
            total: '80',
            description: '测试结果页渲染'
          }),
          heroMeta: ref([]),
          pageHeroMode: ref('graded'),
          hasActiveSubjectiveGrading: ref(false),
          subjectiveStatusSummary: ref({
            pending: 0,
            processing: 0,
            failed: 0,
            graded: 2
          }),
          ringDisplay: ref({
            objectivePercent: 57,
            objectiveLabel: '客观题 32 分',
            subjectiveLabel: '主观题 24 分'
          }),
          objectiveRatio: ref(80),
          subjectiveOverviewText: ref('主观题已出分。'),
          durationSummaryText: ref('用时 168 分钟，标准 180 分钟。'),
          subjectCards: ref([]),
          objectiveResultCells: ref([]),
          wrongObjectiveCount: ref(0),
          shouldShowSecondaryReviewEntry: ref(false),
          objectiveLegendItems: [],
          subjectiveHeatmapCards: ref([]),
          retryOcrErrorText: ref(''),
          retrySubjectiveOcr() {},
          isRetryingSubjectiveOcr: () => false,
          startReview() {},
          goBackToMockExam() {},
          loadResult() {}
        }
      }
    }))

    const { default: ExamResultView } = await import('../../../src/views/ExamResultView.vue')
    const { app, container, errorHandler } = await mountView(ExamResultView, {
      sessionId: 102
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('模考结果')
    expect(container.querySelector('.result-hero-body .hero-ring-card')).not.toBeNull()
    expect(container.querySelector('.result-hero-body .score-ring')).not.toBeNull()
    expect(container.querySelector('.subject-grid')).not.toBeNull()
    expect(container.querySelector('.heatmap-shell')).not.toBeNull()
    expect(container.querySelector('.subjective-band')).not.toBeNull()
    expect(container.querySelector('.result-exit-btn')).toBeNull()
    expect(container.querySelector('.result-head')).not.toBeNull()
    expect(container.querySelector('.result-top-stage')?.contains(container.querySelector('.result-head'))).toBe(false)
    app.unmount()
  })

  it('renders ExamReviewView without runtime binding errors', async () => {
    vi.doMock('../../../src/composables/pages/useExamReviewPage.js', () => ({
      useExamReviewPage() {
        return {
          actionErrorText: ref(''),
          isSavingWrongBook: () => false,
          isInWrongBook: () => false,
          wrongBookButtonLabel: () => '加入错题中心',
          addSingleToWrongBook() {},
          objectiveWrongBookBatchButtonLabel: ref('一键加入 1 道客观错题'),
          canAddObjectiveWrongBookBatch: ref(true),
          isAddingObjectiveWrongBookBatch: ref(false),
          addObjectiveWrongBookBatch() {},
          loading: ref(false),
          errorText: ref(''),
          summary: ref({
            totalReviewItems: 1
          }),
          reviewItems: ref([
            {
              questionUid: 'review-1',
              year: 2025,
              questionId: 1,
              title: '第一题',
              stem: '题干',
              analysis: '解析',
              subject: 'ds',
              subjectLabel: '数据结构',
              type: 'choice'
            }
          ]),
          selectedItem: ref({
            questionUid: 'review-1',
            year: 2025,
            questionId: 1,
            title: '第一题',
            stem: '题干',
            analysis: '解析',
            subject: 'ds',
            subjectLabel: '数据结构',
            type: 'choice'
          }),
          selectedItemReviewModel: ref({
            answerSummaryLabel: '当前状态',
            answerSummaryValue: '已作答',
            headerChips: []
          }),
          reviewScopeLabel: ref('全卷解析'),
          selectedItemTypeLabel: ref('选择题'),
          selectedItemReviewComponent: markRaw({
            render() {
              return h('div', { class: 'review-panel-stub' }, 'review')
            }
          }),
          selectedItemReviewComponentProps: ref({}),
          renderMarkdown: (value) => value,
          loadReviewWorkspace() {},
          handleSelectItem() {},
          handleBack() {},
          shouldCollapseReviewRail: ref(true),
          shouldShowBatchWrongBookAction: ref(false)
        }
      }
    }))

    const { default: ExamReviewView } = await import('../../../src/views/ExamReviewView.vue')
    const { app, container, errorHandler } = await mountView(ExamReviewView, {
      sessionId: 102,
      scope: 'all',
      backLabel: '返回考试结果'
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('考试复盘')
    app.unmount()
  })

  it('renders MockExamView without runtime binding errors', async () => {
    vi.doMock('../../../src/composables/pages/useMockExamPage.js', () => ({
      useMockExamPage() {
        return {
          statsLoading: ref(false),
          historyErrorText: ref(''),
          statsErrorText: ref(''),
          actionErrorText: ref(''),
          creating: ref(false),
          isLoggedIn: ref(true),
          openLoginDialog() {},
          formatScore: (score, total) => `${score}/${total}`,
          formatMinutesCompact: (value) => `${value} 分钟`,
          formatMinutesLong: (value) => `${value} 分钟`,
          historyHydratedOnce: ref(true),
          analyticsReady: ref(true),
          yearCards: ref([
            {
              year: 2025,
              status: { tone: 'review', label: '待复盘' },
              navLabel: '待复盘',
              navTone: 'review',
              navVariant: 'pill',
              metaText: '结果已生成，建议尽快复盘',
              selectedScoreLabel: '最近得分',
              selectedScoreText: '26/40',
              showSelectedScore: true,
              hasAttemptHistory: true
            }
          ]),
          recommendation: ref({ year: 2025, action: 'start' }),
          selectedYear: ref(2025),
          selectedYearCard: ref({
            status: { tone: 'review', label: '待复盘' }
          }),
          selectedYearHistoryRows: ref([
            {
              id: 1,
              year: 2025,
              finalScoreReady: true,
              finalTotalScore: 56,
              finalTotalPossible: 80,
              objectiveScore: 30,
              objectiveTotalScore: 80,
              subjectiveAwardedScore: 26,
              subjectiveTotalScore: 40,
              subjectiveAnsweredCount: 1,
              subjectiveTotalCount: 1,
              roundNo: 3,
              usedMinutes: 120,
              displayDescription: '交卷于 04/02 10:00',
              feedbackSummary: '本轮记录已归档，可以回看本次节奏和失分分布。',
              tags: [
                { label: '第 3 轮', tone: 'blue' },
                { label: '已复盘', tone: 'violet' }
              ],
              showActions: true,
              resultActionLabel: '结果',
              reviewActionLabel: '复盘'
            }
          ]),
          globalOverviewPanel: ref({
            title: '总览',
            progress: {
              label: '覆盖进度',
              value: '4 / 15 套',
              hint: '已完成年份',
              percent: 26.7
            },
            diagnosis: {
              label: '薄弱项',
              value: '计算机网络',
              detail: '正确率最低 (32%)，优先补强'
            },
            accumulation: {
              label: '总题量',
              value: '342 题',
              objectiveText: '客观题 300',
              subjectiveText: '主观题 42'
            }
          }),
          selectedYearSummary: ref('当前年份可直接开始真题模考。'),
          selectedYearFocusFacts: ref([
            { label: '状态', value: '待复盘', detail: '有待复盘结果' },
            { label: '时长', value: '147 分钟', detail: '标准 180 分钟' },
            { label: '轮次', value: '第 10 轮', detail: '留出一点时间' }
          ]),
          heroMeta: ref({
            eyebrow: '当前模考',
            title: '2025 年模考',
            summary: '当前年份可直接开始真题模考。',
            secondaryActionLabel: '看记录'
          }),
          heroTagList: ref([
            { label: '待复盘', tone: 'review' },
            { label: '优先', tone: 'orange' }
          ]),
          heroBannerText: ref('结果已出，直接复盘。'),
          heroBannerActionLabel: ref('复盘'),
          heroBannerActionMode: ref('review'),
          heroBannerStateLabel: ref('待复盘'),
          heroBannerVisible: ref(true),
          dashboardTrendFeedback: ref({
            label: '趋势',
            value: '波动',
            detail: '分数波动，先稳节奏',
            chip: 'TREND',
            tone: 'flat'
          }),
          dashboardStats: ref([
            { label: '本年均分', value: '5.6', detail: '已完成 9 场模考', chip: 'AVERAGE', tone: 'flat' },
            { label: '本年最高分', value: '30/80', detail: '最近交卷 04/15 07:29', chip: 'TOP', tone: 'up' },
            { label: '本年耗时均值', value: '2:30', detail: '平均耗时 2 小时 30 分', chip: 'PACE', tone: 'flat' },
            { label: '本年正确率', value: '6.9%', detail: '最近成绩较低，建议先做错题回顾。', chip: 'ACCURACY', tone: 'down' }
          ]),
          launchChecklist: ref(['进入考试', '保存进度']),
          updateSelectedYear() {},
          handleHeroBannerAction() {},
          openHistoryResult() {},
          openHistoryReview() {}
        }
      }
    }))

    const { default: MockExamView } = await import('../../../src/views/MockExamView.vue')
    const { app, container, errorHandler } = await mountView(MockExamView)

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('真题模考')
    expect(container.textContent).toContain('概览')
    expect(container.textContent).toContain('4 / 15 套')
    expect(container.textContent).toContain('计算机网络')
    expect(container.textContent).toContain('342 题')
    expect(container.textContent).toContain('待复盘')
    expect(container.textContent).toContain('优先')
    expect(container.textContent).toContain('复盘')
    expect(container.textContent).toContain('看记录')
    expect(container.textContent).toContain('结果')
    expect(container.textContent).toContain('复盘')
    expect(container.textContent).toContain('26/40')
    expect(container.textContent).toContain('趋势')
    expect(container.textContent).not.toContain('继续作答')
    expect(container.textContent).not.toContain('结果生成中')
    expect(container.textContent).not.toContain('可复盘')

    const overviewPanel = container.querySelector('.global-overview-panel')
    const campaignShell = container.querySelector('.campaign-shell')
    const moduleHead = container.querySelector('.module-head')
    const overviewCards = container.querySelectorAll('.global-overview-grid .overview-block')
    const heroFooterStats = container.querySelectorAll('.dashboard-panel .hero-footer-stat')
    const yearCards = container.querySelectorAll('.year-nav .year-nav-item')
    const workspaceTitle = container.querySelector('.hero-kicker')
    expect(overviewPanel).not.toBeNull()
    expect(campaignShell).not.toBeNull()
    expect(moduleHead).toBeNull()
    expect(overviewCards).toHaveLength(3)
    expect(heroFooterStats).toHaveLength(4)
    expect(yearCards).toHaveLength(1)
    expect(workspaceTitle?.textContent).toBe('408 计科')
    expect(campaignShell.querySelector('.global-overview-panel')).not.toBeNull()
    expect(campaignShell.querySelector('.hero-panel .hero-footer-stats')).not.toBeNull()
    expect(container.querySelector('.year-task-badges')).toBeNull()
    app.unmount()
  })
})
