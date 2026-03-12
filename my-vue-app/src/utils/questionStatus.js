const STATUS_MAP = {
  未做: 'unseen',
  熟练: 'learned',
  模糊: 'fuzzy',
  不会: 'wrong',
  unseen: 'unseen',
  learned: 'learned',
  fuzzy: 'fuzzy',
  wrong: 'wrong'
}

const STATUS_LABEL_MAP = {
  unseen: '未做',
  learned: '熟练',
  fuzzy: '模糊',
  wrong: '不会'
}

export function normalizeQuestionStatus(status) {
  const normalizedInput = String(status || '').trim()
  return STATUS_MAP[normalizedInput] || 'unseen'
}

export function getQuestionStatusLabel(status) {
  const normalized = normalizeQuestionStatus(status)
  return STATUS_LABEL_MAP[normalized] || '未做'
}

export function getQuestionStatusToneClass(status, prefix = 'status') {
  return `${prefix}-${normalizeQuestionStatus(status)}`
}

export function isUnseenQuestionStatus(status) {
  return normalizeQuestionStatus(status) === 'unseen'
}

export function isWeakQuestionStatus(status) {
  const normalized = normalizeQuestionStatus(status)
  return normalized === 'fuzzy' || normalized === 'wrong'
}
