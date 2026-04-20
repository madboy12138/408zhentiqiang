import { computed } from 'vue'
import { getExamWorkspaceCard } from '@zhentiqiang/frontend-shared/exams/workspace'
import { normalizeExamCode } from '../router/examRouteContext'

function resolveExamTitle(route) {
  const examCode = normalizeExamCode(route?.query?.exam)
  return String(getExamWorkspaceCard(examCode)?.title || '').trim()
}

export function useCurrentExamIdentity(route) {
  const currentExamTitle = computed(() => resolveExamTitle(route))
  const currentExamBrandTitle = computed(() =>
    currentExamTitle.value ? `${currentExamTitle.value}真题墙` : 'zhentiqiang'
  )

  return {
    currentExamTitle,
    currentExamBrandTitle
  }
}
