export function normalizeQuestionUid(value = '') {
  return String(value || '').trim()
}

export function buildLegacyQuestionKey(year, questionId) {
  const normalizedYear = Number(year)
  const normalizedQuestionId = Number(questionId)
  if (!Number.isFinite(normalizedYear) || normalizedYear <= 0) return ''
  if (!Number.isFinite(normalizedQuestionId) || normalizedQuestionId <= 0) return ''
  return `${normalizedYear}-${normalizedQuestionId}`
}

export function getQuestionIdentity(input, fallbackYear = null) {
  if (typeof input === 'string') {
    const questionUid = normalizeQuestionUid(input)
    return {
      questionUid,
      year: Number(fallbackYear) || null,
      questionId: null
    }
  }

  if (!input || typeof input !== 'object') {
    return {
      questionUid: '',
      year: Number(fallbackYear) || null,
      questionId: null
    }
  }

  const questionUid = normalizeQuestionUid(input.questionUid ?? input.question_uid ?? '')
  const year = Number(input.year ?? fallbackYear ?? 0)
  const questionId = Number(input.questionId ?? input.question_id ?? input.id ?? 0)

  return {
    questionUid,
    year: Number.isFinite(year) && year > 0 ? year : null,
    questionId: Number.isFinite(questionId) && questionId > 0 ? questionId : null
  }
}

export function getQuestionKey(input, fallbackYear = null) {
  const identity = getQuestionIdentity(input, fallbackYear)
  if (identity.questionUid) return identity.questionUid
  return buildLegacyQuestionKey(identity.year, identity.questionId)
}

export function buildQuestionNavEntry(input, fallbackYear = null) {
  const identity = getQuestionIdentity(input, fallbackYear)
  return {
    questionUid: identity.questionUid,
    year: identity.year,
    id: identity.questionId,
    questionId: identity.questionId
  }
}
