function normalizeCount(value) {
  const count = Number(value || 0)
  return Number.isFinite(count) && count > 0 ? count : 0
}

function normalizeToken(value) {
  return String(value || '').trim()
}

export function resolveExamResultState(session = {}) {
  const status = normalizeToken(session?.status)
  if (status === 'in_progress') {
    return 'in_progress'
  }
  if (status === 'abandoned') {
    return 'abandoned'
  }
  if (Boolean(session?.finalScoreReady)) {
    return 'finalized'
  }
  if (normalizeCount(session?.subjectiveFailedCount) > 0) {
    return 'grading_failed'
  }
  if (normalizeCount(session?.subjectiveProcessingCount) > 0) {
    return 'grading_processing'
  }
  if (normalizeCount(session?.subjectivePendingCount) > 0) {
    return 'grading_pending'
  }
  return 'awaiting_final_score'
}

export function resolveExamReviewState(session = {}) {
  const status = normalizeToken(session?.status)
  if (status === 'in_progress' || status === 'abandoned') {
    return 'unavailable'
  }
  if (resolveExamResultState(session) !== 'finalized') {
    return 'waiting_result'
  }
  return Boolean(session?.hasReviewed) ? 'reviewed' : 'reviewable'
}

export function resolveExamSessionStates(session = {}) {
  const resultState = resolveExamResultState(session)
  return {
    resultState,
    reviewState: resolveExamReviewState({ ...session, resultState })
  }
}
