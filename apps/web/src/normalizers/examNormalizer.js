import { normalizeQuestion } from './questionNormalizer'
import { getLearningSectionLabel } from '../constants/subjectConfig'
import { resolveExamSessionStates } from '@408zhentiqiang/frontend-shared/domain/exam-session-state'

function normalizeSubjectiveAnswerAttachment(attachment) {
  const url = String(attachment?.url ?? '')
  if (!url) return null
  return {
    url,
    filename: String(attachment?.filename ?? ''),
    contentType: String(attachment?.contentType ?? ''),
    size: Number(attachment?.size ?? 0),
    uploadedAt: String(attachment?.uploadedAt ?? '')
  }
}

function normalizeSubjectiveOcrWarnings(warnings) {
  return Array.isArray(warnings)
    ? warnings.map((item) => String(item || '').trim()).filter(Boolean)
    : []
}

function normalizeDurationRecommendation(item) {
  if (!item) return null
  return {
    standardDurationMinutes: Number(item?.standardDurationMinutes ?? 0),
    recommendedDurationMinutes: Number(item?.recommendedDurationMinutes ?? 0),
    durationVersion: String(item?.durationVersion ?? ''),
    reasonSummary: String(item?.reasonSummary ?? ''),
    protectionTriggered: Boolean(item?.protectionTriggered),
    snapshot: item?.snapshot ?? {}
  }
}

function normalizeToken(value) {
  return String(value || '').trim()
}

export function normalizeExamSession(session) {
  if (!session) return null
  const normalizedSession = {
    id: Number(session?.id ?? 0),
    examCode: String(session?.examCode || ''),
    examName: String(session?.examName || ''),
    mode: String(session?.mode || 'year_full'),
    year: Number(session?.year ?? 0),
    status: String(session?.status || 'in_progress'),
    durationMinutes: Number(session?.durationMinutes ?? 0),
    standardDurationMinutes: Number(session?.standardDurationMinutes ?? 0),
    roundNo: Number(session?.roundNo ?? 0),
    durationSource: String(session?.durationSource ?? ''),
    durationVersion: String(session?.durationVersion ?? ''),
    durationSnapshot: session?.durationSnapshot ?? {},
    startedAt: String(session?.startedAt ?? ''),
    expiresAt: String(session?.expiresAt ?? ''),
    submittedAt: String(session?.submittedAt ?? ''),
    reviewedAt: String(session?.reviewedAt ?? ''),
    hasReviewed: Boolean(session?.hasReviewed ?? session?.reviewedAt),
    objectiveScore: Number(session?.objectiveScore ?? 0),
    objectiveTotalScore: Number(session?.objectiveTotalScore ?? 0),
    usedMinutes: Number(session?.usedMinutes ?? 0),
    answeredCount: Number(session?.answeredCount ?? 0),
    totalCount: Number(session?.totalCount ?? 0),
    subjectiveAnsweredCount: Number(session?.subjectiveAnsweredCount ?? 0),
    subjectiveTotalCount: Number(session?.subjectiveTotalCount ?? 0),
    subjectiveAwardedScore: Number(session?.subjectiveAwardedScore ?? 0),
    subjectiveTotalScore: Number(session?.subjectiveTotalScore ?? 0),
    subjectiveGradedCount: Number(session?.subjectiveGradedCount ?? 0),
    subjectiveFailedCount: Number(session?.subjectiveFailedCount ?? 0),
    subjectivePendingCount: Number(session?.subjectivePendingCount ?? 0),
    subjectiveProcessingCount: Number(session?.subjectiveProcessingCount ?? 0),
    finalTotalScore:
      session?.finalTotalScore == null
        ? null
        : Number(session?.finalTotalScore ?? 0),
    finalTotalPossible:
      session?.finalTotalPossible == null
        ? null
        : Number(session?.finalTotalPossible ?? 0),
    finalScoreReady: Boolean(session?.finalScoreReady)
  }
  const resolvedStates = resolveExamSessionStates({
    ...normalizedSession,
    resultState: session?.resultState,
    reviewState: session?.reviewState
  })
  return {
    ...normalizedSession,
    resultState: String(session?.resultState || resolvedStates.resultState || ''),
    reviewState: String(session?.reviewState || resolvedStates.reviewState || '')
  }
}

export function normalizeExamAnswer(answer) {
  return {
    questionUid: String(answer?.questionUid ?? ''),
    selectedOption: String(answer?.selectedOption ?? ''),
    subjectiveAnswer: String(answer?.subjectiveAnswer ?? ''),
    subjectiveAnswerMode: String(answer?.subjectiveAnswerMode ?? 'text'),
    subjectiveAnswerAttachment: normalizeSubjectiveAnswerAttachment(answer?.subjectiveAnswerAttachment),
    subjectiveOcrText: String(answer?.subjectiveOcrText ?? ''),
    subjectiveOcrStatus: String(answer?.subjectiveOcrStatus ?? 'not_applicable'),
    subjectiveOcrWarnings: normalizeSubjectiveOcrWarnings(answer?.subjectiveOcrWarnings),
    subjectiveOcrError: String(answer?.subjectiveOcrError ?? ''),
    subjectiveOcrProcessedAt: String(answer?.subjectiveOcrProcessedAt ?? ''),
    isMarked: Boolean(answer?.isMarked),
    savedAt: String(answer?.savedAt ?? ''),
    isCorrect: typeof answer?.isCorrect === 'boolean'
      ? answer.isCorrect
      : null,
    scoreAwarded: Number(answer?.scoreAwarded ?? 0),
    subjectiveGradingStatus: String(answer?.subjectiveGradingStatus ?? 'not_applicable'),
    subjectiveGradingSummary: String(answer?.subjectiveGradingSummary ?? ''),
    subjectiveGradingResult: answer?.subjectiveGradingResult ?? {},
    scorerKey: String(answer?.subjectiveGradingResult?.scorerKey ?? ''),
    rubricTemplateKey: String(answer?.subjectiveGradingResult?.rubricTemplateKey ?? ''),
    rubricVersion: String(answer?.subjectiveGradingResult?.rubricVersion ?? ''),
    subjectiveGradedAt: String(answer?.subjectiveGradedAt ?? ''),
    subjectiveGradingError: String(answer?.subjectiveGradingError ?? '')
  }
}

export function normalizeExamYearStats(item) {
  return {
    year: Number(item?.year ?? 0),
    attemptCount: Number(item?.attemptCount ?? 0),
    submittedCount: Number(item?.submittedCount ?? 0),
    expiredCount: Number(item?.expiredCount ?? 0),
    averageObjectiveScore: Number(item?.averageObjectiveScore ?? 0),
    averageObjectiveAccuracy: Number(item?.averageObjectiveAccuracy ?? 0),
    bestObjectiveScore: Number(item?.bestObjectiveScore ?? 0),
    bestObjectiveTotalScore: Number(item?.bestObjectiveTotalScore ?? 0),
    latestObjectiveScore: Number(item?.latestObjectiveScore ?? 0),
    latestObjectiveTotalScore: Number(item?.latestObjectiveTotalScore ?? 0),
    latestStatus: String(item?.latestStatus ?? ''),
    latestSubmittedAt: String(item?.latestSubmittedAt ?? ''),
    averageDurationMinutes: Number(item?.averageDurationMinutes ?? 0),
    latestUsedMinutes: Number(item?.latestUsedMinutes ?? 0),
    latestSubjectiveAnsweredCount: Number(item?.latestSubjectiveAnsweredCount ?? 0),
    latestSubjectiveTotalCount: Number(item?.latestSubjectiveTotalCount ?? 0),
    averageSubjectiveAnsweredCount: Number(item?.averageSubjectiveAnsweredCount ?? 0),
    averageSubjectiveTotalCount: Number(item?.averageSubjectiveTotalCount ?? 0),
    trendDelta: Number(item?.trendDelta ?? 0),
    durationRecommendation: normalizeDurationRecommendation(item?.durationRecommendation)
  }
}

function normalizeExamReviewItem(item) {
  const normalizedQuestion = normalizeQuestion(item)
  const section = String(item?.section || normalizedQuestion.section || '')
  const sectionLabel = String(
    item?.sectionLabel ||
    normalizedQuestion.sectionLabel ||
    ((item?.examCode || normalizedQuestion.examCode) && section
      ? getLearningSectionLabel(item?.examCode || normalizedQuestion.examCode, section)
      : '')
  )
  const rubricCorrectAnswer = String(item?.gradingRubric?.extension?.correctAnswer ?? '')
  const gradingAcceptedAnswers = Array.isArray(item?.gradingResult?.extension?.acceptedAnswers)
    ? item.gradingResult.extension.acceptedAnswers
    : []
  const resolvedCorrectAnswer =
    normalizeToken(item?.correctAnswer) ||
    normalizeToken(normalizedQuestion.correctAnswer) ||
    normalizeToken(rubricCorrectAnswer) ||
    normalizeToken(gradingAcceptedAnswers[0])
  return {
    ...normalizedQuestion,
    questionId: Number(item?.questionId ?? normalizedQuestion.id ?? 0),
    examCode: String(item?.examCode || normalizedQuestion.examCode || ''),
    answerType: String(item?.answerType || normalizedQuestion.answerType || ''),
    questionType: String(item?.questionType || normalizedQuestion.questionType || ''),
    questionTypeCode: String(item?.questionTypeCode || normalizedQuestion.questionTypeCode || item?.questionType || ''),
    scorerKey: String(item?.scorerKey || normalizedQuestion.scorerKey || ''),
    rubricTemplateKey: String(item?.rubricTemplateKey || normalizedQuestion.rubricTemplateKey || ''),
    rubricVersion: String(item?.rubricVersion || normalizedQuestion.rubricVersion || ''),
    resultViewKey: String(item?.resultViewKey || normalizedQuestion.resultViewKey || ''),
    section,
    sectionLabel,
    subject: section,
    subjectLabel: sectionLabel,
    selectedOption: String(item?.selectedOption ?? ''),
    subjectiveAnswer: String(item?.subjectiveAnswer ?? ''),
    subjectiveAnswerMode: String(item?.subjectiveAnswerMode ?? 'text'),
    subjectiveAnswerAttachment: normalizeSubjectiveAnswerAttachment(item?.subjectiveAnswerAttachment),
    subjectiveOcrText: String(item?.subjectiveOcrText ?? ''),
    subjectiveOcrStatus: String(item?.subjectiveOcrStatus ?? 'not_applicable'),
    subjectiveOcrWarnings: normalizeSubjectiveOcrWarnings(item?.subjectiveOcrWarnings),
    subjectiveOcrError: String(item?.subjectiveOcrError ?? ''),
    subjectiveOcrProcessedAt: String(item?.subjectiveOcrProcessedAt ?? ''),
    referenceAnswer: String(item?.referenceAnswer ?? ''),
    correctAnswer: resolvedCorrectAnswer,
    scoreAwarded: Number(item?.scoreAwarded ?? 0),
    isCorrect: typeof item?.isCorrect === 'boolean'
      ? item.isCorrect
      : String(item?.status || '') === 'correct'
        ? true
        : String(item?.status || '') === 'wrong'
          ? false
          : null,
    gradingStatus: String(item?.gradingStatus ?? 'not_applicable'),
    gradingSummary: String(item?.gradingSummary ?? ''),
    gradingError: String(item?.gradingError ?? ''),
    gradingResult: item?.gradingResult ?? {},
    gradingSummaryText: String(item?.gradingResult?.summary ?? item?.gradingSummary ?? ''),
    gradedAt: String(item?.gradedAt ?? '')
  }
}

export function normalizeExamYearlyStats(payload) {
  return {
    overall: {
      endedSessionCount: Number(payload?.overall?.endedSessionCount ?? 0),
      submittedSessionCount: Number(payload?.overall?.submittedSessionCount ?? 0),
      expiredSessionCount: Number(payload?.overall?.expiredSessionCount ?? 0),
      averageObjectiveScore: Number(payload?.overall?.averageObjectiveScore ?? 0),
      averageObjectiveAccuracy: Number(payload?.overall?.averageObjectiveAccuracy ?? 0),
      averageDurationMinutes: Number(payload?.overall?.averageDurationMinutes ?? 0),
      bestObjectiveScore: Number(payload?.overall?.bestObjectiveScore ?? 0),
      bestObjectiveTotalScore: Number(payload?.overall?.bestObjectiveTotalScore ?? 0),
      bestYear: Number(payload?.overall?.bestYear ?? 0),
      latestObjectiveScore: Number(payload?.overall?.latestObjectiveScore ?? 0),
      latestObjectiveTotalScore: Number(payload?.overall?.latestObjectiveTotalScore ?? 0),
      latestYear: Number(payload?.overall?.latestYear ?? 0),
      latestSubmittedAt: String(payload?.overall?.latestSubmittedAt ?? ''),
      latestUsedMinutes: Number(payload?.overall?.latestUsedMinutes ?? 0),
      recentTrendDelta: Number(payload?.overall?.recentTrendDelta ?? 0)
    },
    years: Array.isArray(payload?.years) ? payload.years.map(normalizeExamYearStats) : [],
    trend: Array.isArray(payload?.trend)
      ? payload.trend.map((item) => ({
          sessionId: Number(item?.sessionId ?? 0),
          year: Number(item?.year ?? 0),
          status: String(item?.status || ''),
          objectiveScore: Number(item?.objectiveScore ?? 0),
          objectiveTotalScore: Number(item?.objectiveTotalScore ?? 0),
          objectiveAccuracy: Number(item?.objectiveAccuracy ?? 0),
          submittedAt: String(item?.submittedAt ?? ''),
          usedMinutes: Number(item?.usedMinutes ?? 0),
          subjectiveAnsweredCount: Number(item?.subjectiveAnsweredCount ?? 0),
          subjectiveTotalCount: Number(item?.subjectiveTotalCount ?? 0)
        }))
      : []
  }
}

export function normalizeExamResult(payload) {
  const sectionItems = Array.isArray(payload?.sections) ? payload.sections : []
  return {
    session: normalizeExamSession(payload?.session),
    summary: {
      objectiveAccuracy: Number(payload?.summary?.objectiveAccuracy ?? 0),
      subjectivePendingCount: Number(payload?.summary?.subjectivePendingCount ?? 0),
      subjectiveQueuedCount: Number(payload?.summary?.subjectiveQueuedCount ?? 0),
      subjectiveProcessingCount: Number(payload?.summary?.subjectiveProcessingCount ?? 0),
      subjectiveFailedCount: Number(payload?.summary?.subjectiveFailedCount ?? 0),
      subjectiveGradedCount: Number(payload?.summary?.subjectiveGradedCount ?? 0),
      reviewableCount: Number(payload?.summary?.reviewableCount ?? 0)
    },
    sections: Array.isArray(sectionItems)
      ? sectionItems.map((item) => ({
          section: String(item?.section || ''),
          label: String(item?.label || ''),
          correct: Number(item?.correct ?? 0),
          submitted: Number(item?.submitted ?? 0),
          total: Number(item?.total ?? 0)
        }))
      : [],
    objectiveItems: Array.isArray(payload?.objectiveItems)
      ? payload.objectiveItems.map((item) => normalizeExamReviewItem(item))
      : [],
    wrongItems: Array.isArray(payload?.wrongItems)
      ? payload.wrongItems.map((item) => normalizeExamReviewItem(item))
      : [],
    subjectiveItems: Array.isArray(payload?.subjectiveItems)
      ? payload.subjectiveItems.map((item) => normalizeExamReviewItem(item))
      : []
  }
}

export function normalizeExamReviewPayload(payload) {
  return {
    session: normalizeExamSession(payload?.session),
    summary: {
      totalReviewItems: Number(payload?.summary?.totalReviewItems ?? 0)
    },
    items: Array.isArray(payload?.items) ? payload.items.map(normalizeExamReviewItem) : []
  }
}
