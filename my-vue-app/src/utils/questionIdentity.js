export function normalizeQuestionUid(value = '') {
  return String(value || '').trim()
}

export function getQuestionIdentity(input) {
  if (typeof input === 'string') {
    const questionUid = normalizeQuestionUid(input)
    return {
      questionUid,
      year: null,
      questionId: null
    }
  }

  if (!input || typeof input !== 'object') {
    return {
      questionUid: '',
      year: null,
      questionId: null
    }
  }

  const questionUid = normalizeQuestionUid(input.questionUid ?? input.question_uid ?? '')
  const year = Number(input.year ?? 0)
  const questionId = Number(input.questionId ?? input.question_id ?? input.id ?? 0)

  return {
    questionUid,
    year: Number.isFinite(year) && year > 0 ? year : null,
    questionId: Number.isFinite(questionId) && questionId > 0 ? questionId : null
  }
}

export function getQuestionKey(input) {
  return getQuestionIdentity(input).questionUid
}

export function buildQuestionNavEntry(input) {
  const identity = getQuestionIdentity(input)
  return {
    questionUid: identity.questionUid,
    year: identity.year,
    id: identity.questionId,
    questionId: identity.questionId
  }
}
