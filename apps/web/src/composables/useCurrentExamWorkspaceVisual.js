import { computed, unref } from 'vue'
import { normalizeExamCode } from '../router/examRouteContext'
import { buildWorkspaceAccentStyle, getWorkspaceCardByExamCode } from '../utils/examWorkspaceVisuals'

export function useCurrentExamWorkspaceVisual(routeOrExamCode) {
  const currentExamCode = computed(() => {
    if (typeof routeOrExamCode === 'string') return normalizeExamCode(routeOrExamCode)
    const candidate =
      typeof routeOrExamCode === 'object' && routeOrExamCode !== null && 'value' in routeOrExamCode
        ? unref(routeOrExamCode)
        : routeOrExamCode
    const queryExam = typeof candidate === 'object' && candidate ? candidate?.query?.exam : candidate
    return normalizeExamCode(queryExam)
  })

  const currentExamWorkspaceCard = computed(() => getWorkspaceCardByExamCode(currentExamCode.value))
  const currentExamAccentStyle = computed(() => buildWorkspaceAccentStyle(currentExamWorkspaceCard.value))

  return {
    currentExamCode,
    currentExamWorkspaceCard,
    currentExamAccentStyle
  }
}
