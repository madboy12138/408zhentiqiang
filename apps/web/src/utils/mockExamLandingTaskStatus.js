import { resolveExamSessionStates } from '@408zhentiqiang/frontend-shared/domain/exam-session-state'

function resolveHistoryTime(item) {
  return Date.parse(item?.submittedAt || item?.startedAt || '') || 0
}

export function isSubjectiveUpdatingSession(session) {
  if (!session) return false
  const { resultState } = resolveExamSessionStates(session)
  return (
    resultState === 'grading_pending' ||
    resultState === 'grading_processing' ||
    resultState === 'grading_failed' ||
    resultState === 'awaiting_final_score'
  )
}

export function isReviewRecommendedSession(session) {
  if (!session) return false
  const { reviewState } = resolveExamSessionStates(session)
  return reviewState === 'reviewable'
}

export function buildMockExamYearTaskState(historyItems = [], options = {}) {
  const activeSessionId = Number(options?.activeSessionId || 0)
  const rows = [...(Array.isArray(historyItems) ? historyItems : [])]
    .filter((item) => Number(item?.id || 0) !== activeSessionId)
    .sort((left, right) => resolveHistoryTime(right) - resolveHistoryTime(left))

  const rowsByYear = new Map()
  for (const item of rows) {
    const year = Number(item?.year || 0)
    if (!year) continue
    if (!rowsByYear.has(year)) {
      rowsByYear.set(year, [])
    }
    rowsByYear.get(year).push(item)
  }

  const reviewCandidateIdByYear = new Map()
  const updatingCandidateIdByYear = new Map()

  for (const [year, yearRows] of rowsByYear.entries()) {
    const reviewCandidate = yearRows.find((item) => isReviewRecommendedSession(item))
    const updatingCandidate = yearRows.find((item) => isSubjectiveUpdatingSession(item))

    if (reviewCandidate?.id) {
      reviewCandidateIdByYear.set(year, Number(reviewCandidate.id))
    }
    if (updatingCandidate?.id) {
      updatingCandidateIdByYear.set(year, Number(updatingCandidate.id))
    }
  }

  return {
    rows,
    rowsByYear,
    reviewCandidateIdByYear,
    updatingCandidateIdByYear
  }
}
