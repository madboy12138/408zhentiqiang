/**
 * useQuestionDrawerNav
 * 抽屉内题目导航管理（上一题/下一题、进度、状态色）。
 */
import { computed, ref, watch } from 'vue'
import { buildQuestionNavEntry, getQuestionKey } from '../utils/questionIdentity'

export function useQuestionDrawerNav(props, emit) {
  const localCurrentKey = ref('')

  function normalizeEntry(entry) {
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

  const drawerStatusToneClass = computed(() => {
    const map = {
      熟练: 'tone-learned',
      learned: 'tone-learned',
      模糊: 'tone-fuzzy',
      fuzzy: 'tone-fuzzy',
      不会: 'tone-wrong',
      wrong: 'tone-wrong'
    }
    return map[props.selectedTag] || 'tone-unseen'
  })

  watch(
    () => [props.currentQuestionUid, props.currentId, props.currentYear],
    () => {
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
    drawerStatusToneClass,
    handlePrev,
    handleNext
  }
}
