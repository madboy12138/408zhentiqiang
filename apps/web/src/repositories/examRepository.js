import {
  normalizeExamAnswer,
  normalizeExamResult,
  normalizeExamReviewPayload,
  normalizeExamSession,
  normalizeExamYearlyStats
} from '../normalizers/examNormalizer'
import { normalizeOverviewStats } from '../normalizers/overviewStatsNormalizer'
import { normalizeQuestionList } from '../normalizers/questionNormalizer'
import { getApiBaseUrl, requestJson } from '../services/apiClient'

export async function createExamSession({ examCode = '', mode = 'year_full', year }) {
  try {
    const payload = await requestJson('/api/v1/exams/sessions', {
      method: 'POST',
      auth: true,
      data: { examCode: String(examCode || '').trim(), mode, year },
      defaultErrorMessage: '创建考试失败，请稍后重试'
    })

    return {
      session: normalizeExamSession(payload?.session),
      items: normalizeQuestionList(payload?.items)
    }
  } catch (error) {
    const conflictSessionId = Number(error?.detail?.sessionId || error?.payload?.detail?.sessionId || 0)
    const conflictReason = String(error?.detail?.reason || error?.payload?.detail?.reason || '').trim()
    if (error?.status === 409 && conflictSessionId > 0) {
      error.sessionId = conflictSessionId
      error.conflictReason = conflictReason
    }
    throw error
  }
}

export async function fetchExamSessionDetail(sessionId, examCode) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}`, {
    query: {
      examCode: String(examCode || '').trim()
    },
    auth: true,
    defaultErrorMessage: '获取考试详情失败，请稍后重试'
  })

  return {
    session: normalizeExamSession(payload?.session),
    items: normalizeQuestionList(payload?.items),
    answers: (Array.isArray(payload?.answers) ? payload.answers : []).map(normalizeExamAnswer),
    serverNow: String(payload?.serverNow || '')
  }
}

export async function saveExamAnswer(sessionId, questionUid, answerPayload) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/answers/${questionUid}`, {
    method: 'PUT',
    auth: true,
    query: {
      examCode: String(answerPayload?.examCode || '').trim()
    },
    data: {
      selectedOption: answerPayload?.selectedOption || '',
      subjectiveAnswer: answerPayload?.subjectiveAnswer || '',
      subjectiveAnswerMode: answerPayload?.subjectiveAnswerMode || 'text',
      isMarked: Boolean(answerPayload?.isMarked)
    },
    defaultErrorMessage: '保存作答失败，请稍后重试'
  })

  return {
    message: payload?.message || '',
    savedAt: payload?.savedAt || '',
    answer: normalizeExamAnswer(payload?.answer)
  }
}

export async function uploadExamSubjectiveAnswerImage(sessionId, questionUid, examCodeOrFile, maybeFile) {
  const hasExplicitExamCode = typeof examCodeOrFile === 'string'
  const examCode = hasExplicitExamCode ? examCodeOrFile : ''
  const file = hasExplicitExamCode ? maybeFile : examCodeOrFile
  const formData = new FormData()
  formData.append('file', file)

  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/answers/${questionUid}/image`, {
    method: 'POST',
    auth: true,
    query: {
      examCode: String(examCode || '').trim()
    },
    body: formData,
    defaultErrorMessage: '主观题作答图片上传失败，请稍后重试'
  })

  return {
    message: String(payload?.message || ''),
    attachment: normalizeExamAnswer({
      questionUid,
      subjectiveAnswerAttachment: payload?.attachment
    }).subjectiveAnswerAttachment,
    savedAt: String(payload?.savedAt || ''),
    answer: normalizeExamAnswer(payload?.answer)
  }
}

export async function retryExamSubjectiveAnswerOcr(sessionId, questionUid, examCode) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/answers/${questionUid}/ocr/retry`, {
    method: 'POST',
    auth: true,
    query: {
      examCode: String(examCode || '').trim()
    },
    defaultErrorMessage: '重新识别作答图片失败，请稍后重试'
  })

  return {
    message: String(payload?.message || ''),
    queued: Boolean(payload?.queued),
    answer: normalizeExamAnswer(payload?.answer)
  }
}

export async function submitExamSession(sessionId, examCode) {
  return await requestJson(`/api/v1/exams/sessions/${sessionId}/submit`, {
    method: 'POST',
    auth: true,
    query: {
      examCode: String(examCode || '').trim()
    },
    defaultErrorMessage: '交卷失败，请稍后重试'
  })
}

export async function abandonExamSession(sessionId, examCode) {
  return await requestJson(`/api/v1/exams/sessions/${sessionId}/abandon`, {
    method: 'POST',
    auth: true,
    query: {
      examCode: String(examCode || '').trim()
    },
    defaultErrorMessage: '放弃考试失败，请稍后重试'
  })
}

export async function fetchExamSessionResult(sessionId, examCode) {
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/result`, {
    query: {
      examCode: String(examCode || '').trim()
    },
    auth: true,
    defaultErrorMessage: '获取考试结果失败，请稍后重试'
  })

  return normalizeExamResult(payload)
}

export async function fetchExamLandingData(examCode) {
  const payload = await requestJson('/api/v1/exams/landing', {
    query: {
      examCode: String(examCode || '').trim()
    },
    auth: true,
    defaultErrorMessage: '获取模考首页失败，请稍后重试'
  })

  return {
    currentSession: normalizeExamSession(payload?.currentSession),
    historyItems: (Array.isArray(payload?.historyItems) ? payload.historyItems : []).map(normalizeExamSession),
    examStats: normalizeExamYearlyStats(payload?.examStats),
    overviewStats: normalizeOverviewStats(payload?.overviewStats)
  }
}

export async function fetchExamYearlyStats(examCode) {
  const payload = await requestJson('/api/v1/exams/stats/yearly', {
    query: {
      examCode: String(examCode || '').trim()
    },
    auth: true,
    defaultErrorMessage: '获取考试统计失败，请稍后重试'
  })

  return normalizeExamYearlyStats(payload)
}

export async function fetchExamSessionReview(sessionId, examCode, scope = 'reviewable') {
  const reviewScope = String(scope || 'reviewable')
  const payload = await requestJson(`/api/v1/exams/sessions/${sessionId}/review`, {
    auth: true,
    query: {
      examCode: String(examCode || '').trim(),
      scope: reviewScope
    },
    defaultErrorMessage: '获取考试复盘失败，请稍后重试'
  })

  return normalizeExamReviewPayload(payload)
}

export async function createExamStreamToken({ channel, sessionId, year, examCode } = {}) {
  const payload = await requestJson('/api/v1/exams/streams/token', {
    method: 'POST',
    auth: true,
    data: {
      channel,
      sessionId,
      year,
      examCode: String(examCode || '').trim()
    },
    defaultErrorMessage: '建立考试状态订阅失败，请稍后重试'
  })

  return {
    token: String(payload?.token || ''),
    expiresAt: String(payload?.expiresAt || '')
  }
}

export function buildExamStreamUrl(token) {
  const base = getApiBaseUrl().replace(/\/$/, '')
  return `${base}/api/v1/exams/stream?token=${encodeURIComponent(String(token || ''))}`
}
