const STATUS_MAP = {
  unanswered: 'unanswered',
  correct: 'correct',
  wrong: 'wrong',
  answered: 'answered'
}

const STATUS_LABEL_MAP = {
  unanswered: '未做',
  correct: '已做做对',
  wrong: '已做做错',
  answered: '已提交'
}

export function normalizeQuestionStatus(status) {
  const normalizedInput = String(status || '').trim()
  return STATUS_MAP[normalizedInput] || 'unanswered'
}

export function getQuestionStatusLabel(status) {
  const normalized = normalizeQuestionStatus(status)
  return STATUS_LABEL_MAP[normalized] || '未做'
}

export function getQuestionStatusToneClass(status, prefix = 'status') {
  return `${prefix}-${normalizeQuestionStatus(status)}`
}

export function isUnseenQuestionStatus(status) {
  return normalizeQuestionStatus(status) === 'unanswered'
}

export function isWeakQuestionStatus(status) {
  const normalized = normalizeQuestionStatus(status)
  return normalized === 'wrong'
}

export function resolveSubmissionStatus({
  questionType = '',
  isCorrect = null,
  selectedOption = '',
  subjectiveAnswer = ''
} = {}) {
  const normalizedType = String(questionType || '').trim()

  if (normalizedType === 'choice') {
    if (typeof isCorrect === 'boolean') {
      return isCorrect ? 'correct' : 'wrong'
    }
    return String(selectedOption || '').trim() ? 'wrong' : 'unanswered'
  }

  return String(subjectiveAnswer || '').trim() ? 'answered' : 'unanswered'
}
