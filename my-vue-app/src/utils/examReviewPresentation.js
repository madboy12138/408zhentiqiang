import { getSpecialPracticeGroup } from '../question-types/registry'
import { getSyllabusPointName } from '../data/questionBank/syllabus'

export function reviewResultTone(item) {
  if (getSpecialPracticeGroup(item?.type) === 'choice') {
    if (!item?.selectedOption) return 'unanswered'
    return item.selectedOption === item.correctAnswer ? 'correct' : 'wrong'
  }
  const gradingStatus = String(item?.gradingStatus || item?.subjectiveGradingStatus || 'not_applicable')
  if (gradingStatus === 'graded') return 'subjective-graded'
  if (gradingStatus === 'failed') return 'subjective-failed'
  if (gradingStatus === 'pending' || gradingStatus === 'processing') return 'subjective-pending'
  return item?.subjectiveAnswer ? 'subjective' : 'unanswered'
}

export function reviewPointLine(item) {
  const pointId = Array.isArray(item?.pointIds) ? item.pointIds.find(Boolean) : ''
  return pointId ? getSyllabusPointName(pointId) : '未标注知识点'
}

export function reviewSubjectLine(item) {
  return item?.subjectLabel || item?.subject || '未分类'
}

export function reviewResultLabel(item) {
  if (getSpecialPracticeGroup(item?.type) === 'choice') {
    if (!item?.selectedOption) return '未答'
    return item.selectedOption === item.correctAnswer ? '正确' : '错误'
  }
  const gradingStatus = String(item?.gradingStatus || item?.subjectiveGradingStatus || 'not_applicable')
  if (gradingStatus === 'graded') {
    const totalScore = Number(item?.score ?? 0)
    return totalScore > 0 ? `${Number(item?.scoreAwarded ?? 0)}/${totalScore}` : '已判分'
  }
  if (gradingStatus === 'failed') return '判分失败'
  if (gradingStatus === 'processing' || gradingStatus === 'pending') {
    return item?.subjectiveAnswer ? '已作答' : '未作答'
  }
  return item?.subjectiveAnswer ? '已作答' : '未作答'
}

export function reviewSecondaryLine(item) {
  const subject = reviewSubjectLine(item)
  const point = reviewPointLine(item)
  if (subject && point && point !== '未标注知识点') return `${subject} · ${point}`
  if (subject) return subject
  if (point) return point
  return '未分类'
}

export function stripMarkdownText(value) {
  return String(value || '')
    .replace(/!\[[^\]]*]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]+)]\([^)]*\)/g, '$1')
    .replace(/[`*_>#~-]/g, ' ')
    .replace(/\$+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function shouldUseCompactOptionLayout(item) {
  const options = Array.isArray(item?.options) ? item.options : []
  if (options.length < 2 || options.length > 4) return false

  return options.every((option) => {
    const raw = String(option?.text || '')
    const plainText = stripMarkdownText(raw)
    if (!plainText) return false
    if (raw.includes('\n') || raw.includes('$$') || raw.includes('```') || raw.includes('<br')) {
      return false
    }
    return plainText.length <= 18
  })
}

export function optionState(item, optionKey) {
  if (!item) return 'default'
  if (item.correctAnswer === optionKey) return 'correct'
  if (item.selectedOption === optionKey && item.selectedOption !== item.correctAnswer) return 'wrong'
  return 'default'
}

export function optionStateIcon(item, optionKey) {
  const state = optionState(item, optionKey)
  if (state === 'correct') return '✓'
  if (state === 'wrong') return '✗'
  return ''
}
