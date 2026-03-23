import { requestJson } from './apiClient'

function normalizeQuestion(item) {
  return {
    dbId: Number(item?.dbId ?? item?.id ?? 0),
    questionUid: String(item?.questionUid || ''),
    questionNo: Number(item?.questionId ?? item?.id ?? 0),
    id: Number(item?.questionId ?? item?.id ?? 0),
    year: Number(item?.year ?? 0),
    type: item?.type || 'choice',
    subject: item?.subject || 'ds',
    subjectLabel: item?.subjectLabel || '',
    title: item?.title || '',
    stem: item?.stem || '',
    analysis: item?.analysis || '',
    pointIds: Array.isArray(item?.pointIds) ? item.pointIds : [],
    options: Array.isArray(item?.options) ? item.options : [],
    answer: item?.answer || '',
    subQuestions: Array.isArray(item?.subQuestions) ? item.subQuestions : [],
    orderNo: Number(item?.orderNo ?? 0),
    score: Number(item?.score ?? 0)
  }
}

function normalizeSession(session) {
  if (!session) return null
  return {
    id: Number(session?.id ?? 0),
    mode: session?.mode || 'year_full',
    year: Number(session?.year ?? 0),
    status: session?.status || 'in_progress',
    durationMinutes: Number(session?.durationMinutes ?? 0),
    startedAt: session?.startedAt || '',
    expiresAt: session?.expiresAt || '',
    submittedAt: session?.submittedAt || '',
    objectiveScore: Number(session?.objectiveScore ?? 0),
    objectiveTotalScore: Number(session?.objectiveTotalScore ?? 0),
    usedMinutes: Number(session?.usedMinutes ?? 0),
    subjectiveAnsweredCount: Number(session?.subjectiveAnsweredCount ?? 0),
    subjectiveTotalCount: Number(session?.subjectiveTotalCount ?? 0)
  }
}

function normalizeAnswer(answer) {
  return {
    questionUid: String(answer?.questionUid || ''),
    selectedOption: String(answer?.selectedOption || ''),
    subjectiveAnswer: String(answer?.subjectiveAnswer || ''),
    isMarked: Boolean(answer?.isMarked),
    savedAt: answer?.savedAt || '',
    isCorrect: typeof answer?.isCorrect === 'boolean' ? answer.isCorrect : null,
    scoreAwarded: Number(answer?.scoreAwarded ?? 0)
  }
}

function normalizeResult(payload) {
  return {
    session: normalizeSession(payload?.session),
    summary: {
      objectiveAccuracy: Number(payload?.summary?.objectiveAccuracy ?? 0),
      subjectivePendingCount: Number(payload?.summary?.subjectivePendingCount ?? 0),
      reviewableCount: Number(payload?.summary?.reviewableCount ?? 0)
    },
    subjects: Array.isArray(payload?.subjects)
      ? payload.subjects.map((item) => ({
          subject: item?.subject || '',
          label: item?.label || '',
          correct: Number(item?.correct ?? 0),
          submitted: Number(item?.submitted ?? 0),
          total: Number(item?.total ?? 0)
        }))
      : [],
    objectiveItems: Array.isArray(payload?.objectiveItems)
      ? payload.objectiveItems.map((item) => ({
          questionUid: String(item?.questionUid || ''),
          year: Number(item?.year ?? 0),
          questionId: Number(item?.questionId ?? 0),
          subject: item?.subject || '',
          subjectLabel: item?.subjectLabel || '',
          title: item?.title || '',
          selectedOption: String(item?.selectedOption || ''),
          correctAnswer: String(item?.correctAnswer || ''),
          status: String(item?.status || '')
        }))
      : [],
    wrongItems: Array.isArray(payload?.wrongItems)
      ? payload.wrongItems.map((item) => ({
          questionUid: String(item?.questionUid || ''),
          year: Number(item?.year ?? 0),
          questionId: Number(item?.questionId ?? 0),
          subject: item?.subject || '',
          subjectLabel: item?.subjectLabel || '',
          title: item?.title || '',
          selectedOption: String(item?.selectedOption || ''),
          correctAnswer: String(item?.correctAnswer || '')
        }))
      : [],
    subjectiveItems: Array.isArray(payload?.subjectiveItems)
      ? payload.subjectiveItems.map((item) => ({
          questionUid: String(item?.questionUid || ''),
          year: Number(item?.year ?? 0),
          questionId: Number(item?.questionId ?? 0),
          subject: item?.subject || '',
          subjectLabel: item?.subjectLabel || '',
          title: item?.title || '',
          subjectiveAnswer: String(item?.subjectiveAnswer || '')
        }))
      : []
  }
}

function normalizeYearStats(item) {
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
    latestStatus: item?.latestStatus || '',
    latestSubmittedAt: item?.latestSubmittedAt || '',
    averageDurationMinutes: Number(item?.averageDurationMinutes ?? 0),
    latestUsedMinutes: Number(item?.latestUsedMinutes ?? 0),
    latestSubjectiveAnsweredCount: Number(item?.latestSubjectiveAnsweredCount ?? 0),
    latestSubjectiveTotalCount: Number(item?.latestSubjectiveTotalCount ?? 0),
    averageSubjectiveAnsweredCount: Number(item?.averageSubjectiveAnsweredCount ?? 0),
    averageSubjectiveTotalCount: Number(item?.averageSubjectiveTotalCount ?? 0),
    trendDelta: Number(item?.trendDelta ?? 0)
  }
}

function normalizeYearlyStats(payload) {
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
      latestSubmittedAt: payload?.overall?.latestSubmittedAt || '',
      latestUsedMinutes: Number(payload?.overall?.latestUsedMinutes ?? 0),
      recentTrendDelta: Number(payload?.overall?.recentTrendDelta ?? 0)
    },
    years: Array.isArray(payload?.years) ? payload.years.map(normalizeYearStats) : [],
    trend: Array.isArray(payload?.trend)
      ? payload.trend.map((item) => ({
          sessionId: Number(item?.sessionId ?? 0),
          year: Number(item?.year ?? 0),
          status: item?.status || '',
          objectiveScore: Number(item?.objectiveScore ?? 0),
          objectiveTotalScore: Number(item?.objectiveTotalScore ?? 0),
          objectiveAccuracy: Number(item?.objectiveAccuracy ?? 0),
          submittedAt: item?.submittedAt || '',
          usedMinutes: Number(item?.usedMinutes ?? 0),
          subjectiveAnsweredCount: Number(item?.subjectiveAnsweredCount ?? 0),
          subjectiveTotalCount: Number(item?.subjectiveTotalCount ?? 0)
        }))
      : []
  }
}

function normalizeReviewItem(item) {
  return {
    questionUid: String(item?.questionUid || ''),
    year: Number(item?.year ?? 0),
    questionId: Number(item?.questionId ?? 0),
    subject: item?.subject || '',
    subjectLabel: item?.subjectLabel || '',
    pointIds: Array.isArray(item?.pointIds) ? item.pointIds : [],
    title: item?.title || '',
    type: item?.type || 'choice',
    stem: item?.stem || '',
    analysis: item?.analysis || '',
    options: Array.isArray(item?.options) ? item.options : [],
    correctAnswer: String(item?.correctAnswer || ''),
    selectedOption: String(item?.selectedOption || ''),
    subjectiveAnswer: String(item?.subjectiveAnswer || ''),
    referenceAnswer: String(item?.referenceAnswer || ''),
    subQuestions: Array.isArray(item?.subQuestions) ? item.subQuestions : [],
    reviewStatus: item?.reviewStatus || 'pending',
    reviewedAt: item?.reviewedAt || ''
  }
}

function normalizeReviewPayload(payload) {
  return {
    session: normalizeSession(payload?.session),
    summary: {
      totalReviewItems: Number(payload?.summary?.totalReviewItems ?? 0),
      understoodCount: Number(payload?.summary?.understoodCount ?? 0),
      weakCount: Number(payload?.summary?.weakCount ?? 0),
      pendingCount: Number(payload?.summary?.pendingCount ?? 0)
    },
    items: Array.isArray(payload?.items) ? payload.items.map(normalizeReviewItem) : []
  }
}

export async function createExamSession({ mode = 'year_full', year, durationMinutes = 180 }) {
  try {
    const payload = await requestJson('/api/v1/exams/sessions', {
      method: 'POST',
      auth: true,
      data: {
        mode,
        year,
        durationMinutes
      },
      defaultErrorMessage: '创建考试失败，请稍后重试'
    })

    return {
      session: normalizeSession(payload?.session),
      items: Array.isArray(payload?.items) ? payload.items.map(normalizeQuestion) : []
    }
  } catch (error) {
    const conflictSessionId = Number(error?.detail?.sessionId || error?.payload?.detail?.sessionId || 0)
    if (error?.status === 409 && conflictSessionId > 0) {
      error.sessionId = conflictSessionId
    }
    throw error
  }
}

export async function fetchCurrentExamSession() {
  const payload = await requestJson('/api/v1/exams/sessions/current', {
    auth: true,
    defaultErrorMessage: '获取当前考试失败，请稍后重试'
  })
  return normalizeSession(payload?.session)
}

export async function fetchExamSessionDetail(sessionId) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}`, {
    auth: true,
    defaultErrorMessage: '获取考试详情失败，请稍后重试'
  })

  return {
    session: normalizeSession(payload?.session),
    items: Array.isArray(payload?.items) ? payload.items.map(normalizeQuestion) : [],
    answers: Array.isArray(payload?.answers) ? payload.answers.map(normalizeAnswer) : [],
    serverNow: payload?.serverNow || ''
  }
}

export async function saveExamAnswer(sessionId, questionUid, answerPayload) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/answers/${questionUid}`, {
    method: 'PUT',
    auth: true,
    data: {
      selectedOption: answerPayload?.selectedOption || '',
      subjectiveAnswer: answerPayload?.subjectiveAnswer || '',
      isMarked: Boolean(answerPayload?.isMarked)
    },
    defaultErrorMessage: '保存作答失败，请稍后重试'
  })

  return {
    message: payload?.message || '',
    savedAt: payload?.savedAt || '',
    answer: normalizeAnswer(payload?.answer)
  }
}

export async function submitExamSession(sessionId) {
  return await requestJson(`/api/v1/exams/sessions/${sessionId}/submit`, {
    method: 'POST',
    auth: true,
    defaultErrorMessage: '交卷失败，请稍后重试'
  })
}

export async function fetchExamSessionResult(sessionId) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/result`, {
    auth: true,
    defaultErrorMessage: '获取考试结果失败，请稍后重试'
  })
  return normalizeResult(payload)
}

export async function fetchExamHistory() {
  const payload = await requestJson('/api/v1/exams/history', {
    auth: true,
    defaultErrorMessage: '获取考试记录失败，请稍后重试'
  })
  return Array.isArray(payload?.items) ? payload.items.map(normalizeSession) : []
}

export async function fetchExamYearlyStats() {
  const payload = await requestJson('/api/v1/exams/stats/yearly', {
    auth: true,
    defaultErrorMessage: '获取考试统计失败，请稍后重试'
  })
  return normalizeYearlyStats(payload)
}

export async function fetchExamSessionReview(sessionId, scope = 'reviewable') {
  const reviewScope = String(scope || 'reviewable')
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/review?scope=${encodeURIComponent(reviewScope)}`, {
    auth: true,
    defaultErrorMessage: '获取考试复盘失败，请稍后重试'
  })
  return normalizeReviewPayload(payload)
}

export async function updateExamReviewItem(sessionId, questionUid, { reviewStatus }, scope = 'reviewable') {
  const reviewScope = String(scope || 'reviewable')
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/review/${questionUid}?scope=${encodeURIComponent(reviewScope)}`, {
    method: 'PUT',
    auth: true,
    data: {
      reviewStatus: reviewStatus || 'pending'
    },
    defaultErrorMessage: '更新复盘状态失败，请稍后重试'
  })

  return {
    message: payload?.message || '',
    item: normalizeReviewItem(payload?.item),
    summary: {
      totalReviewItems: Number(payload?.summary?.totalReviewItems ?? 0),
      understoodCount: Number(payload?.summary?.understoodCount ?? 0),
      weakCount: Number(payload?.summary?.weakCount ?? 0),
      pendingCount: Number(payload?.summary?.pendingCount ?? 0)
    }
  }
}
