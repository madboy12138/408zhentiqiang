/**
 * useQuestionDrawerNav
 * 抽屉内题目导航管理（上一题/下一题与进度）。
 */
import { computed, ref, watch } from 'vue'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'

export function useQuestionDrawerNav(props, emit) {
  const localCurrentKey = ref('')

  function normalizeEntry(entry) {
    // 导航列表里的 entry 可能来自不同工作区，这里统一归一化成同一种身份结构。
    const normalized = buildQuestionNavEntry(entry, props.currentYear)
    return {
      questionUid: normalized.questionUid,
      id: normalized.id,
      year: normalized.year,
      raw: entry
    }
  }

  function buildEntryKey(entry) {
    return getQuestionKey(normalizeEntry(entry), props.currentYear)
  }

  function buildCurrentKey() {
    // 当前题也按同一套 key 规则生成，这样才能和 idList 中的 entry 精确对齐。
    return getQuestionKey(
      {
        questionUid: props.currentQuestionUid,
        id: props.currentId,
        year: props.currentYear
      },
      props.currentYear
    )
  }

  const currentIndex = computed(() => props.idList.findIndex((entry) => buildEntryKey(entry) === localCurrentKey.value))
  const totalCount = computed(() => props.idList.length)
  const hasPrev = computed(() => currentIndex.value > 0)
  const hasNext = computed(() => currentIndex.value >= 0 && currentIndex.value < totalCount.value - 1)
  const nextActionText = computed(() => (hasNext.value ? '下一题' : '关闭'))

  const progressText = computed(() => {
    if (currentIndex.value < 0 || totalCount.value === 0) return '0/0'
    return `${currentIndex.value + 1}/${totalCount.value}`
  })

  watch(
    () => [props.currentQuestionUid, props.currentId, props.currentYear],
    () => {
      // 外层切题时同步刷新本地游标，确保抽屉按钮和外部路由始终指向同一题。
      localCurrentKey.value = buildCurrentKey()
    },
    { immediate: true }
  )

  function emitNavigateTarget(entry) {
    const normalized = normalizeEntry(entry)
    if (!normalized.questionUid && !Number.isFinite(normalized.id)) return
    emit('navigate-id', {
      questionUid: normalized.questionUid,
      id: normalized.id,
      year: normalized.year
    })
  }

  function handlePrev() {
    if (!hasPrev.value) return
    const targetEntry = props.idList[currentIndex.value - 1]
    // 本地先更新游标，再通知外层切题，避免按钮文案和进度出现一拍延迟。
    localCurrentKey.value = buildEntryKey(targetEntry)
    emitNavigateTarget(targetEntry)
  }

  function handleNext() {
    if (!hasNext.value) {
      emit('close')
      return
    }
    const targetEntry = props.idList[currentIndex.value + 1]
    localCurrentKey.value = buildEntryKey(targetEntry)
    emitNavigateTarget(targetEntry)
  }

  return {
    localCurrentKey,
    hasPrev,
    hasNext,
    nextActionText,
    progressText,
    handlePrev,
    handleNext
  }
}
