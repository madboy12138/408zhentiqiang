import { computed } from 'vue'
import { getExamWorkspaceCard } from '@zhentiqiang/frontend-shared/exams/workspace'
import { normalizeExamCode } from '../router/examRouteContext'

function resolveExamTitle(route) {
  const examCode = resolveExamCode(route)
  return String(getExamWorkspaceCard(examCode)?.title || '').trim()
}

function resolveExamCode(route) {
  return normalizeExamCode(route?.query?.exam)
}

export function useCurrentExamIdentity(route) {
  const currentExamCode = computed(() => resolveExamCode(route))
  const currentExamTitle = computed(() => resolveExamTitle(route))
  const currentExamBrandTitle = computed(() =>
    currentExamTitle.value ? `${currentExamTitle.value}真题墙` : 'zhentiqiang'
  )

  return {
    currentExamCode,
    currentExamTitle,
    currentExamBrandTitle
  }
}
