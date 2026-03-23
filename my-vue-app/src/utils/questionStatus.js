const STATUS_MAP = {
  // 兼容历史标签值，避免老数据在迁移期丢失状态语义。
  未做: 'unanswered',
  unanswered: 'unanswered',
  unseen: 'unanswered',
  熟练: 'correct',
  learned: 'correct',
  correct: 'correct',
  已做做对: 'correct',
  不会: 'wrong',
  wrong: 'wrong',
  已做做错: 'wrong',
  模糊: 'answered',
  fuzzy: 'answered',
  answered: 'answered',
  submitted: 'answered',
  已提交: 'answered'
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
