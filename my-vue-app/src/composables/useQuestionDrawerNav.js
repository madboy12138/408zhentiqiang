/**
 * useQuestionDrawerNav
 * 抽屉内题目导航管理（上一题/下一题、进度、状态色）。
 */
import { computed, ref, watch } from 'vue'

export function useQuestionDrawerNav(props, emit) {
  const localCurrentId = ref(props.currentId)

  const currentIndex = computed(() => props.idList.findIndex((id) => id === localCurrentId.value))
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
    () => props.currentId,
    (next) => {
      localCurrentId.value = next
    },
    { immediate: true }
  )

  function handlePrev() {
    if (!hasPrev.value) return
    const targetId = props.idList[currentIndex.value - 1]
    localCurrentId.value = targetId
    emit('navigate-id', targetId)
  }

  function handleNext() {
    if (!hasNext.value) {
      emit('close')
      return
    }
    const targetId = props.idList[currentIndex.value + 1]
    localCurrentId.value = targetId
    emit('navigate-id', targetId)
  }

  return {
    localCurrentId,
    hasPrev,
    hasNext,
    nextActionText,
    progressText,
    drawerStatusToneClass,
    handlePrev,
    handleNext
  }
}
