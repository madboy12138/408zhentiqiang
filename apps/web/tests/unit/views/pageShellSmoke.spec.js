import { afterEach, describe, expect, it, vi } from 'vitest'
import { computed, createApp, h, markRaw, nextTick, ref } from 'vue'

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
  vi.doUnmock('../../../src/composables/pages/useSpecialPracticePage.js')
  vi.doUnmock('../../../src/composables/pages/useExamResultPage.js')
  vi.doUnmock('../../../src/composables/pages/useExamReviewPage.js')
  vi.doUnmock('../../../src/composables/pages/useMockExamPage.js')
})

describe('route page smoke', () => {
  it('renders SpecialPracticeView without runtime binding errors', async () => {
    vi.doMock('../../../src/composables/pages/useSpecialPracticePage.js', () => ({
      useSpecialPracticePage() {
        return {
          currentSubject: ref('ds'),
          selectedChapterId: ref('all'),
          selectedPointId: ref('all'),
          keyword: ref(''),
          expandedChapterMap: ref({}),
          subjectNameMap: { ds: '数据结构' },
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
          pickSubject() {},
          chooseChapter() {},
          handleChapterClick() {},
          choosePoint() {},
          toggleChapter() {}
        }
      }
    }))

    const { default: SpecialPracticeView } = await import('../../../src/views/SpecialPracticeView.vue')
    const { app, container, errorHandler } = await mountView(SpecialPracticeView, {
      subjectConfig: [{ key: 'ds', name: '数据结构', tone: 'ds', icon: 'D' }],
      questions: [],
      selectedQuestionUid: '',
      activeQuestionYear: null,
      emptyText: '暂无题目数据。'
    })

    expect(errorHandler).not.toHaveBeenCalled()
    expect(container.textContent).toContain('数据结构专项')
    app.unmount()
  })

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
          subjectCards: ref([]),
          objectiveResultCells: ref([]),
          wrongObjectiveCount: ref(0),
          objectiveLegendItems: [],
          subjectiveHeatmapCards: ref([]),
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
              status: { tone: 'review', label: '可复盘' },
              ringColor: '#2563eb',
              scoreRingPercent: 72,
              scoreRingLabel: '72%'
            }
          ]),
          recommendation: ref({ year: 2025, action: 'start' }),
          selectedYear: ref(2025),
          selectedYearCard: ref({
            status: { tone: 'review', label: '可复盘' }
          }),
          selectedYearHistoryRows: ref([
            {
              id: 1,
              finalScoreReady: true,
              finalTotalScore: 56,
              finalTotalPossible: 80,
              objectiveScore: 30,
              objectiveTotalScore: 80,
              subjectiveAwardedScore: 26,
              subjectiveTotalScore: 40,
              subjectiveAnsweredCount: 1,
              subjectiveTotalCount: 1,
              usedMinutes: 120,
              displayDescription: '交卷时间：04/02 10:00',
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
              detail: '综合正确率垫底 (32%)，建议专项攻克'
            },
            accumulation: {
              label: '总练习题量',
              value: '342 题',
              objectiveText: '客观题 300',
              subjectiveText: '主观题 42'
            }
          }),
          selectedYearSummary: ref('当前年份可直接开始真题模考。'),
          selectedYearFocusFacts: ref([]),
          heroBannerText: ref('本场结果已归档，建议立即进入复盘查看逐题反馈。'),
          heroBannerActionLabel: ref('进入复盘'),
          heroBannerActionMode: ref('review'),
          heroBannerStateLabel: ref('可立即复盘'),
          heroBannerVisible: ref(true),
          dashboardStats: ref([]),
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
    expect(container.textContent).toContain('可复盘')
    expect(container.textContent).toContain('进入复盘')
    expect(container.textContent).toContain('查看报告')
    expect(container.textContent).toContain('重新复盘')
    expect(container.textContent).toContain('26/40')
    expect(container.textContent).not.toContain('已完成')
    expect(container.textContent).not.toContain('建议复盘')
    expect(container.textContent).not.toContain('继续作答')
    expect(container.textContent).not.toContain('1 个年份批改中，2 个年份待复盘')

    const overviewPanel = container.querySelector('.global-overview-panel')
    const campaignShell = container.querySelector('.campaign-shell')
    expect(overviewPanel).not.toBeNull()
    expect(campaignShell).not.toBeNull()
    expect(overviewPanel.compareDocumentPosition(campaignShell) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(container.querySelector('.year-task-badges')).toBeNull()
    app.unmount()
  })
})
