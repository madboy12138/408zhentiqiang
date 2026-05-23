import { ref } from 'vue'
import { useMockExamGlobalOverview } from '../../../src/composables/useMockExamGlobalOverview'

describe('useMockExamGlobalOverview', () => {
  it('builds the global overview panel from exam and learning stats', () => {
    const examStatsPayload = ref({
      years: [
        { year: 2026, submittedCount: 2 },
        { year: 2024, submittedCount: 1 },
        { year: 2020, submittedCount: 3 },
        { year: 2019, submittedCount: 1 }
      ]
    })
    const overviewStatsPayload = ref({
      overview: {
        submittedQuestions: 342,
        objectiveSubmittedQuestions: 300,
        subjectiveSubmittedQuestions: 42
      },
      sections: [
        { section: 'ds', label: '数据结构', objectiveSubmittedQuestions: 120, correctRate: 48 },
        { section: 'cn', label: '计算机网络', objectiveSubmittedQuestions: 96, correctRate: 32 }
      ]
    })
    const questionYears = ref([2026, 2025, 2024, 2023, 2022, 2021, 2020, 2019])

    const { globalOverviewPanel } = useMockExamGlobalOverview({
      examStatsPayload,
      overviewStatsPayload,
      questionYears
    })

    expect(globalOverviewPanel.value.title).toBe('总览')
    expect(globalOverviewPanel.value.progress.value).toBe('4 / 8 套')
    expect(globalOverviewPanel.value.progress.percent).toBe(50)
    expect(globalOverviewPanel.value.diagnosis.value).toBe('计算机网络')
    expect(globalOverviewPanel.value.diagnosis.detail).toContain('(32%)')
    expect(globalOverviewPanel.value.accumulation.value).toBe('342 题')
    expect(globalOverviewPanel.value.accumulation.objectiveText).toBe('客观题 300')
    expect(globalOverviewPanel.value.accumulation.subjectiveText).toBe('主观题 42')
  })

  it('falls back when no subject sample is available', () => {
    const { globalOverviewPanel } = useMockExamGlobalOverview({
      examStatsPayload: ref({ years: [] }),
      overviewStatsPayload: ref({
        overview: {
          submittedQuestions: 0,
          objectiveSubmittedQuestions: 0,
          subjectiveSubmittedQuestions: 0
        },
        sections: [{ section: 'cn', label: '计算机网络', objectiveSubmittedQuestions: 0, correctRate: 0 }]
      }),
      questionYears: ref([2026, 2025])
    })

    expect(globalOverviewPanel.value.progress.value).toBe('0 / 2 套')
    expect(globalOverviewPanel.value.progress.percent).toBe(0)
    expect(globalOverviewPanel.value.diagnosis.value).toBe('暂无')
    expect(globalOverviewPanel.value.diagnosis.detail).toContain('完成作答后生成')
  })

  it('keeps zero progress when no years are available', () => {
    const { globalOverviewPanel } = useMockExamGlobalOverview({
      examStatsPayload: ref({ years: [] }),
      overviewStatsPayload: ref(null),
      questionYears: ref([])
    })

    expect(globalOverviewPanel.value.progress.value).toBe('0 / 0 套')
    expect(globalOverviewPanel.value.progress.percent).toBe(0)
  })

  it('degrades gracefully when learning stats fail but exam stats still exist', () => {
    const { globalOverviewPanel } = useMockExamGlobalOverview({
      examStatsPayload: ref({ years: [{ year: 2026, submittedCount: 1 }] }),
      overviewStatsPayload: ref(null),
      questionYears: ref([2026, 2025, 2024])
    })

    expect(globalOverviewPanel.value.progress.value).toBe('1 / 3 套')
    expect(globalOverviewPanel.value.diagnosis.value).toBe('暂无')
    expect(globalOverviewPanel.value.accumulation.value).toBe('--')
  })
})
