import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

const routeState = vi.hoisted(() => ({
  current: {
    query: {
      exam: '408',
      year: '2025'
    }
  }
}))
const routerPushMock = vi.hoisted(() => vi.fn())

vi.mock('vue-router', () => ({
  useRoute: () => routeState.current,
  useRouter: () => ({
    push: routerPushMock
  })
}))

vi.mock('../../../src/composables/pages/useMockExamPage.js', () => ({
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
      selectedYear: ref(2025),
      selectedYearCard: ref({
        status: { tone: 'review', label: '待复盘' }
      }),
      selectedYearHistoryRows: ref([]),
      globalOverviewPanel: ref({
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
      heroMeta: ref({
        eyebrow: '当前模考',
        title: '2025 年模考',
        summary: '当前年份可直接开始真题模考。',
        secondaryActionLabel: '看记录'
      }),
      heroTagList: ref([]),
      heroBannerText: ref('结果已出，直接复盘。'),
      heroBannerActionLabel: ref('复盘'),
      heroBannerActionMode: ref('review'),
      heroBannerStateLabel: ref('待复盘'),
      heroBannerVisible: ref(true),
      resumeConflictDialogOpen: ref(false),
      resumeConflictSession: ref(null),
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
      closeResumeConflictDialog() {},
      confirmResumeConflict() {},
      openHistoryResult() {},
      openHistoryReview() {}
    }
  }
}))

async function mountView() {
  const { default: MockExamView } = await import('../../../src/views/MockExamView.vue')
  const container = document.createElement('div')
  document.body.appendChild(container)
  const app = createApp(MockExamView)
  app.mount(container)
  await nextTick()
  return { app, container }
}

describe('MockExamView special practice entry', () => {
  beforeEach(() => {
    routeState.current = {
      query: {
        exam: '408',
        year: '2025'
      }
    }
    routerPushMock.mockReset()
  })

  afterEach(() => {
    document.body.innerHTML = ''
  })

  it('shows the 408 entry with exam-agnostic copy and routes into practice workspace', async () => {
    const { app, container } = await mountView()

    expect(container.querySelector('.special-practice-entry')).not.toBeNull()
    expect(container.textContent).toContain('专项训练')
    expect(container.textContent).toContain('按章节 / 考点 / 关键词刷题，可作为模考之外的日常训练')
    expect(container.textContent).not.toContain('在 408 科目空间内继续')

    container.querySelector('.special-practice-action')?.dispatchEvent(new MouseEvent('click'))
    await nextTick()

    expect(routerPushMock).toHaveBeenCalledWith({
      path: '/practice',
      query: {
        exam: '408'
      }
    })

    app.unmount()
  })

  it('does not show the entry for unsupported exams', async () => {
    routeState.current = {
      query: {
        exam: '396',
        year: '2025'
      }
    }

    const { app, container } = await mountView()

    expect(container.querySelector('.special-practice-entry')).toBeNull()
    expect(container.textContent).not.toContain('专项训练')

    app.unmount()
  })
})
