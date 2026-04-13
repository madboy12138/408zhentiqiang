import { onBeforeUnmount, onMounted, watch } from 'vue'
import { subscribeQuestionBankUpdates } from '../utils/questionBankSync'

// 题库加载编排层。它把“初始化年份目录、确保当前年份可见、监听题库同步事件”
// 这些副作用从视图里抽出来，避免每个页面都自己拼 watch 和订阅。

export function useQuestionBankLoader({
  questionBankStore,
  selectedYear,
  selectedExamCode,
  selectedSubject,
  refreshAffectedYears,
  ensureSelectedYear = true,
  warmupKnownYears = true,
  warmupConcurrency = 2
} = {}) {
  let unsubscribe = () => {}
  let warmupTimer = 0
  let warmupVersion = 0

  async function initQuestionYears() {
    try {
      // 初始化失败时保留当前缓存，避免页面因为一次网络抖动直接清空年份目录。
      const examCode = String(selectedExamCode?.value || '')
      if (examCode) {
        await questionBankStore?.initYears?.(selectedYear, examCode)
      } else {
        await questionBankStore?.initYears?.(selectedYear)
      }
    } catch {
      // Keep cached years on initialization failure.
    }
  }

  async function ensureVisibleYear(year) {
    try {
      // “可见年份”按需加载，失败时保留当前快照，避免列表闪空。
      const examCode = String(selectedExamCode?.value || '')
      if (examCode) {
        await questionBankStore?.ensureYear?.(year, { examCode })
      } else {
        await questionBankStore?.ensureYear?.(year)
      }
    } catch {
      // Preserve current snapshot on transient fetch failure.
    }
  }

  async function ensureVisibleSubject(subject) {
    try {
      const examCode = String(selectedExamCode?.value || '')
      if (examCode) {
        await questionBankStore?.ensureSubject?.(subject, { examCode })
      } else {
        await questionBankStore?.ensureSubject?.(subject)
      }
      scheduleBackgroundWarmup()
    } catch {
      // Preserve the current matrix while the subject-scoped request is retried by the user navigation path.
    }
  }

  async function ensureAllKnownYears() {
    const examCode = String(selectedExamCode?.value || '')
    const years = Array.isArray(questionBankStore?.years?.value)
      ? questionBankStore.years.value
      : []

    const pendingYears = years.filter(
      (year) => questionBankStore?.requestStateByYear?.[`${examCode}::${year}`] !== 'success'
    )
    const queue = [...pendingYears]
    const workerCount = Math.max(1, Math.min(Number(warmupConcurrency) || 1, queue.length || 1))
    const version = warmupVersion

    async function worker() {
      while (queue.length && version === warmupVersion) {
        const year = queue.shift()
        await ensureVisibleYear(year)
      }
    }

    await Promise.allSettled(Array.from({ length: workerCount }, () => worker()))
  }

  function clearWarmupTimer() {
    if (!warmupTimer) return
    window.clearTimeout(warmupTimer)
    warmupTimer = 0
  }

  function scheduleBackgroundWarmup() {
    if (!warmupKnownYears) return
    clearWarmupTimer()
    const version = ++warmupVersion
    warmupTimer = window.setTimeout(() => {
      warmupTimer = 0
      if (version !== warmupVersion) return
      ensureAllKnownYears()
    }, 600)
  }

  function handleQuestionBankUpdate({ affectedYears } = {}) {
    // 题库内容发生同步后，先刷新年份目录，再按受影响年份做局部强刷。
    initQuestionYears()
    refreshAffectedYears?.(affectedYears, { examCode: String(selectedExamCode?.value || '') })
  }

  onMounted(() => {
    initQuestionYears()
    unsubscribe = subscribeQuestionBankUpdates(handleQuestionBankUpdate)
  })

  onBeforeUnmount(() => {
    unsubscribe()
    clearWarmupTimer()
    warmupVersion += 1
  })

  if (ensureSelectedYear) {
    watch(
      () => [String(selectedExamCode?.value || ''), Number(selectedYear?.value || 0)],
      ([examCode, year]) => {
        if (!examCode || !year) return
        ensureVisibleYear(year)
      },
      { immediate: true }
    )
  }

  watch(
    () => String(selectedExamCode?.value || ''),
    (examCode) => {
      if (!examCode) return
      initQuestionYears()
    },
    { immediate: true }
  )

  watch(
    () => String(selectedSubject?.value || '').trim(),
    (subject) => {
      if (!subject) return
      ensureVisibleSubject(subject)
    },
    { immediate: true }
  )

  watch(
    () => `${String(selectedExamCode?.value || '')}:${questionBankStore?.years?.value?.join?.('|') || ''}`,
    () => {
      scheduleBackgroundWarmup()
    }
  )

  return {
    initQuestionYears,
    ensureVisibleYear,
    ensureVisibleSubject,
    ensureAllKnownYears
  }
}
