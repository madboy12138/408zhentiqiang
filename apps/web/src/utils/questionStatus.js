const STATUS_MAP = {
  unanswered: 'unanswered',
  correct: 'correct',
  wrong: 'wrong',
  answered: 'answered'
}

const STATUS_LABEL_MAP = {
  unanswered: '未做',
  correct: '已做对',
  wrong: '已做错',
  answered: '已提交'
}

const WRONG_BOOK_STATUS_META = {
  unanswered: {
    label: '待复盘',
    tone: 'pending'
  },
  wrong: {
    label: '待复盘',
    tone: 'pending'
  },
  answered: {
    label: '已复盘',
    tone: 'reviewed'
  },
  correct: {
    label: '已掌握',
    tone: 'mastered'
  }
}

export function normalizeQuestionStatus(status) {
  const normalizedInput = String(status || '').trim()
  return STATUS_MAP[normalizedInput] || 'unanswered'
}

export function getQuestionStatusLabel(status) {
  const normalized = normalizeQuestionStatus(status)
  return STATUS_LABEL_MAP[normalized] || '未做'
}

export function getWrongBookStatusMeta(status) {
  const normalized = normalizeQuestionStatus(status)
  return WRONG_BOOK_STATUS_META[normalized] || WRONG_BOOK_STATUS_META.unanswered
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

  if (normalizedType === 'choice' || normalizedType === 'blank') {
    if (typeof isCorrect === 'boolean') {
      return isCorrect ? 'correct' : 'wrong'
    }
    const answerValue = normalizedType === 'blank' ? subjectiveAnswer : selectedOption
    return String(answerValue || '').trim() ? 'wrong' : 'unanswered'
  }

  return String(subjectiveAnswer || '').trim() ? 'answered' : 'unanswered'
}
