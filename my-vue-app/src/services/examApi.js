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
    objectiveTotalScore: Number(session?.objectiveTotalScore ?? 0)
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
      subjectivePendingCount: Number(payload?.summary?.subjectivePendingCount ?? 0)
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
    wrongItems: Array.isArray(payload?.wrongItems)
      ? payload.wrongItems.map((item) => ({
          questionUid: String(item?.questionUid || ''),
          year: Number(item?.year ?? 0),
          questionId: Number(item?.questionId ?? 0),
          subject: item?.subject || '',
          title: item?.title || '',
          selectedOption: String(item?.selectedOption || ''),
          correctAnswer: String(item?.correctAnswer || '')
        }))
      : []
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
