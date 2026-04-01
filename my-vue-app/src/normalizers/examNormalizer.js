import { normalizeQuestion } from './questionNormalizer'

export function normalizeExamSession(session) {
  if (!session) return null
  return {
    id: Number(session?.id ?? 0),
    mode: String(session?.mode || 'year_full'),
    year: Number(session?.year ?? 0),
    status: String(session?.status || 'in_progress'),
    durationMinutes: Number(session?.durationMinutes ?? session?.duration_minutes ?? 0),
    startedAt: String(session?.startedAt ?? session?.started_at ?? ''),
    expiresAt: String(session?.expiresAt ?? session?.expires_at ?? ''),
    submittedAt: String(session?.submittedAt ?? session?.submitted_at ?? ''),
    reviewedAt: String(session?.reviewedAt ?? session?.reviewed_at ?? ''),
    hasReviewed: Boolean(session?.hasReviewed ?? session?.has_reviewed ?? session?.reviewedAt ?? session?.reviewed_at),
    objectiveScore: Number(session?.objectiveScore ?? session?.objective_score ?? 0),
    objectiveTotalScore: Number(session?.objectiveTotalScore ?? session?.objective_total_score ?? 0),
    usedMinutes: Number(session?.usedMinutes ?? session?.used_minutes ?? 0),
    subjectiveAnsweredCount: Number(session?.subjectiveAnsweredCount ?? session?.subjective_answered_count ?? 0),
    subjectiveTotalCount: Number(session?.subjectiveTotalCount ?? session?.subjective_total_count ?? 0),
    subjectiveAwardedScore: Number(session?.subjectiveAwardedScore ?? session?.subjective_awarded_score ?? 0),
    subjectiveTotalScore: Number(session?.subjectiveTotalScore ?? session?.subjective_total_score ?? 0),
    subjectiveGradedCount: Number(session?.subjectiveGradedCount ?? session?.subjective_graded_count ?? 0),
    subjectiveFailedCount: Number(session?.subjectiveFailedCount ?? session?.subjective_failed_count ?? 0),
    subjectivePendingCount: Number(session?.subjectivePendingCount ?? session?.subjective_pending_count ?? 0),
    subjectiveProcessingCount: Number(session?.subjectiveProcessingCount ?? session?.subjective_processing_count ?? 0),
    finalTotalScore:
      session?.finalTotalScore == null && session?.final_total_score == null
        ? null
        : Number(session?.finalTotalScore ?? session?.final_total_score ?? 0),
    finalTotalPossible:
      session?.finalTotalPossible == null && session?.final_total_possible == null
        ? null
        : Number(session?.finalTotalPossible ?? session?.final_total_possible ?? 0),
    finalScoreReady: Boolean(session?.finalScoreReady ?? session?.final_score_ready)
  }
}

export function normalizeExamAnswer(answer) {
  return {
    questionUid: String(answer?.questionUid ?? answer?.question_uid ?? ''),
    selectedOption: String(answer?.selectedOption ?? answer?.selected_option ?? ''),
    subjectiveAnswer: String(answer?.subjectiveAnswer ?? answer?.subjective_answer ?? ''),
    isMarked: Boolean(answer?.isMarked ?? answer?.is_marked),
    savedAt: String(answer?.savedAt ?? answer?.saved_at ?? ''),
    isCorrect: typeof answer?.isCorrect === 'boolean'
      ? answer.isCorrect
      : typeof answer?.is_correct === 'boolean'
        ? answer.is_correct
        : null,
    scoreAwarded: Number(answer?.scoreAwarded ?? answer?.score_awarded ?? 0),
    subjectiveGradingStatus: String(answer?.subjectiveGradingStatus ?? answer?.subjective_grading_status ?? 'not_applicable'),
    subjectiveGradingSummary: String(answer?.subjectiveGradingSummary ?? answer?.subjective_grading_summary ?? ''),
    subjectiveGradingResult: answer?.subjectiveGradingResult ?? answer?.subjective_grading_result ?? {},
    subjectiveGradedAt: String(answer?.subjectiveGradedAt ?? answer?.subjective_graded_at ?? ''),
    subjectiveGradingError: String(answer?.subjectiveGradingError ?? answer?.subjective_grading_error ?? '')
  }
}

export function normalizeExamYearStats(item) {
  return {
    year: Number(item?.year ?? 0),
    attemptCount: Number(item?.attemptCount ?? item?.attempt_count ?? 0),
    submittedCount: Number(item?.submittedCount ?? item?.submitted_count ?? 0),
    expiredCount: Number(item?.expiredCount ?? item?.expired_count ?? 0),
    averageObjectiveScore: Number(item?.averageObjectiveScore ?? item?.average_objective_score ?? 0),
    averageObjectiveAccuracy: Number(item?.averageObjectiveAccuracy ?? item?.average_objective_accuracy ?? 0),
    bestObjectiveScore: Number(item?.bestObjectiveScore ?? item?.best_objective_score ?? 0),
    bestObjectiveTotalScore: Number(item?.bestObjectiveTotalScore ?? item?.best_objective_total_score ?? 0),
    latestObjectiveScore: Number(item?.latestObjectiveScore ?? item?.latest_objective_score ?? 0),
    latestObjectiveTotalScore: Number(item?.latestObjectiveTotalScore ?? item?.latest_objective_total_score ?? 0),
    latestStatus: String(item?.latestStatus ?? item?.latest_status ?? ''),
    latestSubmittedAt: String(item?.latestSubmittedAt ?? item?.latest_submitted_at ?? ''),
    averageDurationMinutes: Number(item?.averageDurationMinutes ?? item?.average_duration_minutes ?? 0),
    latestUsedMinutes: Number(item?.latestUsedMinutes ?? item?.latest_used_minutes ?? 0),
    latestSubjectiveAnsweredCount: Number(item?.latestSubjectiveAnsweredCount ?? item?.latest_subjective_answered_count ?? 0),
    latestSubjectiveTotalCount: Number(item?.latestSubjectiveTotalCount ?? item?.latest_subjective_total_count ?? 0),
    averageSubjectiveAnsweredCount: Number(item?.averageSubjectiveAnsweredCount ?? item?.average_subjective_answered_count ?? 0),
    averageSubjectiveTotalCount: Number(item?.averageSubjectiveTotalCount ?? item?.average_subjective_total_count ?? 0),
    trendDelta: Number(item?.trendDelta ?? item?.trend_delta ?? 0)
  }
}

function normalizeExamReviewItem(item, fallbackType = 'choice') {
  const normalizedQuestion = normalizeQuestion(item)
  return {
    ...normalizedQuestion,
    type: String(item?.type || fallbackType || normalizedQuestion.type),
    questionId: Number(item?.questionId ?? item?.question_id ?? normalizedQuestion.id ?? 0),
    selectedOption: String(item?.selectedOption ?? item?.selected_option ?? ''),
    subjectiveAnswer: String(item?.subjectiveAnswer ?? item?.subjective_answer ?? ''),
    referenceAnswer: String(item?.referenceAnswer ?? item?.reference_answer ?? ''),
    correctAnswer: String(item?.correctAnswer ?? item?.correct_answer ?? normalizedQuestion.answer ?? ''),
    scoreAwarded: Number(item?.scoreAwarded ?? item?.score_awarded ?? 0),
    gradingStatus: String(item?.gradingStatus ?? item?.grading_status ?? item?.subjectiveGradingStatus ?? item?.subjective_grading_status ?? 'not_applicable'),
    gradingSummary: String(item?.gradingSummary ?? item?.grading_summary ?? item?.subjectiveGradingSummary ?? item?.subjective_grading_summary ?? ''),
    gradingError: String(item?.gradingError ?? item?.grading_error ?? item?.subjectiveGradingError ?? item?.subjective_grading_error ?? ''),
    gradingResult: item?.gradingResult ?? item?.grading_result ?? item?.subjectiveGradingResult ?? item?.subjective_grading_result ?? {},
    gradedAt: String(item?.gradedAt ?? item?.graded_at ?? item?.subjectiveGradedAt ?? item?.subjective_graded_at ?? '')
  }
}

export function normalizeExamYearlyStats(payload) {
  return {
    overall: {
      endedSessionCount: Number(payload?.overall?.endedSessionCount ?? payload?.overall?.ended_session_count ?? 0),
      submittedSessionCount: Number(payload?.overall?.submittedSessionCount ?? payload?.overall?.submitted_session_count ?? 0),
      expiredSessionCount: Number(payload?.overall?.expiredSessionCount ?? payload?.overall?.expired_session_count ?? 0),
      averageObjectiveScore: Number(payload?.overall?.averageObjectiveScore ?? payload?.overall?.average_objective_score ?? 0),
      averageObjectiveAccuracy: Number(payload?.overall?.averageObjectiveAccuracy ?? payload?.overall?.average_objective_accuracy ?? 0),
      averageDurationMinutes: Number(payload?.overall?.averageDurationMinutes ?? payload?.overall?.average_duration_minutes ?? 0),
      bestObjectiveScore: Number(payload?.overall?.bestObjectiveScore ?? payload?.overall?.best_objective_score ?? 0),
      bestObjectiveTotalScore: Number(payload?.overall?.bestObjectiveTotalScore ?? payload?.overall?.best_objective_total_score ?? 0),
      bestYear: Number(payload?.overall?.bestYear ?? payload?.overall?.best_year ?? 0),
      latestObjectiveScore: Number(payload?.overall?.latestObjectiveScore ?? payload?.overall?.latest_objective_score ?? 0),
      latestObjectiveTotalScore: Number(payload?.overall?.latestObjectiveTotalScore ?? payload?.overall?.latest_objective_total_score ?? 0),
      latestYear: Number(payload?.overall?.latestYear ?? payload?.overall?.latest_year ?? 0),
      latestSubmittedAt: String(payload?.overall?.latestSubmittedAt ?? payload?.overall?.latest_submitted_at ?? ''),
      latestUsedMinutes: Number(payload?.overall?.latestUsedMinutes ?? payload?.overall?.latest_used_minutes ?? 0),
      recentTrendDelta: Number(payload?.overall?.recentTrendDelta ?? payload?.overall?.recent_trend_delta ?? 0)
    },
    years: Array.isArray(payload?.years) ? payload.years.map(normalizeExamYearStats) : [],
    trend: Array.isArray(payload?.trend)
      ? payload.trend.map((item) => ({
          sessionId: Number(item?.sessionId ?? item?.session_id ?? 0),
          year: Number(item?.year ?? 0),
          status: String(item?.status || ''),
          objectiveScore: Number(item?.objectiveScore ?? item?.objective_score ?? 0),
          objectiveTotalScore: Number(item?.objectiveTotalScore ?? item?.objective_total_score ?? 0),
          objectiveAccuracy: Number(item?.objectiveAccuracy ?? item?.objective_accuracy ?? 0),
          submittedAt: String(item?.submittedAt ?? item?.submitted_at ?? ''),
          usedMinutes: Number(item?.usedMinutes ?? item?.used_minutes ?? 0),
          subjectiveAnsweredCount: Number(item?.subjectiveAnsweredCount ?? item?.subjective_answered_count ?? 0),
          subjectiveTotalCount: Number(item?.subjectiveTotalCount ?? item?.subjective_total_count ?? 0)
        }))
      : []
  }
}

export function normalizeExamResult(payload) {
  return {
    session: normalizeExamSession(payload?.session),
    summary: {
      objectiveAccuracy: Number(payload?.summary?.objectiveAccuracy ?? payload?.summary?.objective_accuracy ?? 0),
      subjectivePendingCount: Number(payload?.summary?.subjectivePendingCount ?? payload?.summary?.subjective_pending_count ?? 0),
      subjectiveQueuedCount: Number(payload?.summary?.subjectiveQueuedCount ?? payload?.summary?.subjective_queued_count ?? 0),
      subjectiveProcessingCount: Number(payload?.summary?.subjectiveProcessingCount ?? payload?.summary?.subjective_processing_count ?? 0),
      subjectiveFailedCount: Number(payload?.summary?.subjectiveFailedCount ?? payload?.summary?.subjective_failed_count ?? 0),
      subjectiveGradedCount: Number(payload?.summary?.subjectiveGradedCount ?? payload?.summary?.subjective_graded_count ?? 0),
      reviewableCount: Number(payload?.summary?.reviewableCount ?? payload?.summary?.reviewable_count ?? 0)
    },
    subjects: Array.isArray(payload?.subjects)
      ? payload.subjects.map((item) => ({
          subject: String(item?.subject || ''),
          label: String(item?.label || ''),
          correct: Number(item?.correct ?? 0),
          submitted: Number(item?.submitted ?? 0),
          total: Number(item?.total ?? 0)
        }))
      : [],
    objectiveItems: Array.isArray(payload?.objectiveItems)
      ? payload.objectiveItems.map((item) => normalizeExamReviewItem(item, 'choice'))
      : [],
    wrongItems: Array.isArray(payload?.wrongItems)
      ? payload.wrongItems.map((item) => normalizeExamReviewItem(item, 'choice'))
      : [],
    subjectiveItems: Array.isArray(payload?.subjectiveItems)
      ? payload.subjectiveItems.map((item) => normalizeExamReviewItem(item, 'subjective'))
      : []
  }
}

export function normalizeExamReviewPayload(payload) {
  return {
    session: normalizeExamSession(payload?.session),
    summary: {
      totalReviewItems: Number(payload?.summary?.totalReviewItems ?? payload?.summary?.total_review_items ?? 0)
    },
    items: Array.isArray(payload?.items) ? payload.items.map(normalizeExamReviewItem) : []
  }
}
