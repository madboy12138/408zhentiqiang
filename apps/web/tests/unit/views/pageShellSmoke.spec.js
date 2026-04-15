import { afterEach, describe, expect, it, vi } from 'vitest'
import { computed, createApp, h, markRaw, nextTick, ref } from 'vue'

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
            subjects: [],
            objectiveItems: [],
            subjectiveItems: []
          }),
          heroState: ref({
            eyebrow: '2025 年真题模考',
            kicker: '本场模拟成绩已生成',
            mode: 'graded',
            status: '结果已更新',
            title: '最终总分',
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
          subjectiveOverviewText: ref('主观题结果已全部生成。'),
          durationSummaryText: ref('本场训练总用时 168 分钟。'),
          subjectCards: ref([]),
          objectiveResultCells: ref([]),
          wrongObjectiveCount: ref(0),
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
    expect(container.textContent).toContain('真题模考结果')
    expect(container.querySelector('.dual-track-grid')?.querySelectorAll('.track-card')).toHaveLength(2)
    expect(container.querySelector('.subject-grid')).not.toBeNull()
    expect(container.querySelector('.heatmap-shell')).not.toBeNull()
    expect(container.querySelector('.subjective-band')).not.toBeNull()
    expect(container.querySelector('.result-exit-btn')).not.toBeNull()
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
          wrongBookButtonLabel: () => '加入错题本',
          addSingleToWrongBook() {},
          objectiveWrongBookBatchButtonLabel: ref('一键加入 1 道客观错题'),
          objectiveWrongBookBatchHint: ref('仅加入已作答且判错的客观题；主观题、未答题和正确题不会加入错题本。'),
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
          footerBackText: () => '返回考试结果'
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
              displayDescription: '交卷时间：04/02 10:00',
              feedbackSummary: '本轮记录已归档，可以回看本次节奏和失分分布。',
              tags: [
                { label: '第 3 轮', tone: 'blue' },
                { label: '已复盘', tone: 'violet' }
              ],
              resultActionLabel: '查看报告',
              reviewActionLabel: '重新复盘'
            }
          ]),
          globalOverviewPanel: ref({
            title: '全局刷卷总览 (Global Overview)',
            progress: {
              label: '历年覆盖进度',
              value: '4 / 15 套',
              hint: '已通关历年卷',
              percent: 26.7
            },
            diagnosis: {
              label: '全局薄弱诊断',
              value: '计算机网络',
              detail: '综合正确率垫底 (32%)，建议优先补强'
            },
            accumulation: {
              label: '总练习题量',
              value: '342 题',
              objectiveText: '客观题 300',
              subjectiveText: '主观题 42'
            }
          }),
          selectedYearSummary: ref('当前年份可直接开始真题模考。'),
          selectedYearFocusFacts: ref([
            { label: '当前状态', value: '待复盘', detail: '当前有一场结果待复盘' },
            { label: '推荐时长', value: '147 分钟', detail: '标准 180 分钟' },
            { label: '训练轮次', value: '第 10 轮', detail: '上一轮表现偏低，本轮小幅放宽时间' }
          ]),
          heroMeta: ref({
            eyebrow: '当前训练卷',
            title: '2025 年真题模拟',
            summary: '当前年份可直接开始真题模考。',
            secondaryActionLabel: '查看记录'
          }),
          heroTagList: ref([
            { label: '待复盘', tone: 'review' },
            { label: '建议优先', tone: 'orange' }
          ]),
          heroBannerText: ref('本场结果已归档，建议立即进入复盘查看逐题反馈。'),
          heroBannerActionLabel: ref('进入复盘'),
          heroBannerActionMode: ref('review'),
          heroBannerStateLabel: ref('待复盘'),
          heroBannerVisible: ref(true),
          dashboardTrendFeedback: ref({
            label: '趋势反馈',
            value: '波动',
            detail: '分数仍在波动，建议先把节奏拉稳',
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
    expect(container.textContent).toContain('全局刷卷总览')
    expect(container.textContent).toContain('4 / 15 套')
    expect(container.textContent).toContain('计算机网络')
    expect(container.textContent).toContain('342 题')
    expect(container.textContent).toContain('待复盘')
    expect(container.textContent).toContain('建议优先')
    expect(container.textContent).toContain('进入复盘')
    expect(container.textContent).toContain('查看记录')
    expect(container.textContent).toContain('查看报告')
    expect(container.textContent).toContain('重新复盘')
    expect(container.textContent).toContain('26/40')
    expect(container.textContent).toContain('趋势反馈')
    expect(container.textContent).not.toContain('继续作答')
    expect(container.textContent).not.toContain('结果生成中')
    expect(container.textContent).not.toContain('可复盘')

    const overviewPanel = container.querySelector('.global-overview-panel')
    const campaignShell = container.querySelector('.campaign-shell')
    const moduleHead = container.querySelector('.module-head')
    const overviewCards = container.querySelectorAll('.global-overview-grid .overview-block')
    const heroFooterStats = container.querySelectorAll('.dashboard-panel .hero-footer-stat')
    const yearCards = container.querySelectorAll('.year-nav .year-nav-item')
    const workspaceTitle = container.querySelector('.workspace-title h1')
    expect(overviewPanel).not.toBeNull()
    expect(campaignShell).not.toBeNull()
    expect(moduleHead).toBeNull()
    expect(overviewCards).toHaveLength(3)
    expect(heroFooterStats).toHaveLength(4)
    expect(yearCards).toHaveLength(1)
    expect(workspaceTitle?.textContent).toBe('历年题卷')
    expect(campaignShell.querySelector('.global-overview-panel')).not.toBeNull()
    expect(campaignShell.querySelector('.hero-panel .hero-footer-stats')).not.toBeNull()
    expect(container.querySelector('.year-task-badges')).toBeNull()
    app.unmount()
  })
})
