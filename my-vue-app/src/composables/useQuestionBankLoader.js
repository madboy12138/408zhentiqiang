import { onBeforeUnmount, onMounted, watch } from 'vue'
import { subscribeQuestionBankUpdates } from '../utils/questionBankSync'

// 题库加载编排层。它把“初始化年份目录、确保当前年份可见、监听题库同步事件”
// 这些副作用从视图里抽出来，避免每个页面都自己拼 watch 和订阅。

export function useQuestionBankLoader({
  questionBankStore,
  selectedYear,
  refreshAffectedYears
} = {}) {
  let unsubscribe = () => {}

  async function initQuestionYears() {
    try {
      // 初始化失败时保留当前缓存，避免页面因为一次网络抖动直接清空年份目录。
      await questionBankStore?.initYears?.(selectedYear)
    } catch {
      // Keep cached years on initialization failure.
    }
  }

  async function ensureVisibleYear(year) {
    try {
      // “可见年份”按需加载，失败时保留当前快照，避免列表闪空。
      await questionBankStore?.ensureYear?.(year)
    } catch {
      // Preserve current snapshot on transient fetch failure.
    }
  }

  async function ensureAllKnownYears() {
    const years = Array.isArray(questionBankStore?.years?.value)
      ? questionBankStore.years.value
      : []

    // 已知年份会依次预热，这样跨年份切换时尽量直接命中缓存。
    for (const year of years) {
      await ensureVisibleYear(year)
    }
  }

  function handleQuestionBankUpdate({ affectedYears } = {}) {
    // 题库内容发生同步后，先刷新年份目录，再按受影响年份做局部强刷。
    initQuestionYears()
    refreshAffectedYears?.(affectedYears)
  }

  onMounted(() => {
    initQuestionYears()
    unsubscribe = subscribeQuestionBankUpdates(handleQuestionBankUpdate)
  })

  onBeforeUnmount(() => {
    unsubscribe()
  })

  watch(
    () => Number(selectedYear?.value || 0),
    (year) => {
      if (!year) return
      ensureVisibleYear(year)
    },
    { immediate: true }
  )

  watch(
    () => questionBankStore?.years?.value?.slice?.() || [],
    () => {
      ensureAllKnownYears()
    },
    { immediate: true }
  )

  return {
    initQuestionYears,
    ensureVisibleYear,
    ensureAllKnownYears
  }
}
