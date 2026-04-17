import { resolveQuestionUiType } from '@408zhentiqiang/frontend-shared/domain/question-taxonomy'

function normalizeQuestionType(item = {}) {
  const explicitType = String(item?.type || '').trim().toLowerCase()
  if (explicitType) {
    return explicitType
  }
  return resolveQuestionUiType(item)
}

function normalizeOption(value) {
  return String(value || '').trim().toUpperCase()
}

function normalizeGradingStatus(item = {}) {
  return String(item?.gradingStatus || 'not_applicable').trim() || 'not_applicable'
}

function normalizeScore(value) {
  const score = Number(value ?? 0)
  return Number.isFinite(score) ? score : 0
}

function resolveChoiceOutcome(item = {}) {
  const selectedOption = normalizeOption(item?.selectedOption)
  const correctAnswer = normalizeOption(item?.correctAnswer)
  const isCorrect = Boolean(selectedOption && correctAnswer && selectedOption === correctAnswer)

  return {
    type: 'choice',
    key: isCorrect ? 'correct' : 'wrong',
    label: isCorrect ? '正确' : '错误',
    tone: isCorrect ? 'correct' : 'wrong',
    chipTone: isCorrect ? 'correct' : 'wrong',
    scoreText: '',
    isAnswered: Boolean(selectedOption),
    isFinal: true
  }
}

function resolveBlankOutcome(item = {}) {
  const subjectiveAnswer = String(item?.subjectiveAnswer || '').trim()
  const matchStatus = String(item?.gradingResult?.extension?.matchStatus || '').trim()
  const matchedAnswer = String(item?.gradingResult?.extension?.matchedAnswer || '').trim()
  const scoreAwarded = normalizeScore(item?.scoreAwarded)
  const totalScore = normalizeScore(item?.score)
  const scoreText = totalScore > 0 ? `${scoreAwarded}/${totalScore}` : ''

  if (!subjectiveAnswer) {
    return {
      type: 'blank',
      key: 'blank-unanswered',
      label: '未作答',
      tone: 'unanswered',
      chipTone: 'unanswered',
      scoreText,
      summary: '填空题未作答',
      matchedAnswer: '',
      isAnswered: false,
      isFinal: true,
      isGraded: true
    }
  }

  if (matchStatus === 'matched' || (totalScore > 0 && scoreAwarded >= totalScore)) {
    return {
      type: 'blank',
      key: 'blank-correct',
      label: '正确',
      tone: 'correct',
      chipTone: 'correct',
      scoreText,
      summary: '填空题答对',
      matchedAnswer,
      isAnswered: true,
      isFinal: true,
      isGraded: true
    }
  }

  return {
    type: 'blank',
    key: 'blank-wrong',
    label: '错误',
    tone: 'wrong',
    chipTone: 'wrong',
    scoreText,
    summary: '填空题答错',
    matchedAnswer: '',
    isAnswered: true,
    isFinal: true,
    isGraded: true
  }
}

function resolveSubjectiveGradedOutcome(item = {}) {
  const scoreAwarded = normalizeScore(item?.scoreAwarded)
  const totalScore = normalizeScore(item?.score)
  const scoreText = totalScore > 0 ? `${scoreAwarded}/${totalScore}` : ''

  if (totalScore > 0 && scoreAwarded >= totalScore) {
    return {
      key: 'subjective-correct',
      label: '完全正确',
      tone: 'correct',
      chipTone: 'correct',
      scoreText
    }
  }

  if (scoreAwarded > 0) {
    return {
      key: 'subjective-partial',
      label: '部分正确',
      tone: 'subjective-partial',
      chipTone: 'subjective-partial',
      scoreText
    }
  }

  return {
    key: 'subjective-wrong',
    label: '错误',
    tone: 'wrong',
    chipTone: 'wrong',
    scoreText
  }
}

function resolveSubjectiveOutcome(item = {}) {
  const subjectiveAnswer = String(item?.subjectiveAnswer || '').trim()
  const hasAttachment = Boolean(String(item?.subjectiveAnswerAttachment?.url || '').trim())
  const isAnswered = Boolean(subjectiveAnswer || hasAttachment)

  if (!isAnswered) {
    return {
      type: 'subjective',
      key: 'subjective-unanswered',
      label: '未答',
      tone: 'unanswered',
      chipTone: 'unanswered',
      scoreText: '',
      isAnswered: false,
      isFinal: true,
      isGraded: false
    }
  }

  const gradingStatus = normalizeGradingStatus(item)

  if (gradingStatus === 'graded') {
    return {
      type: 'subjective',
      ...resolveSubjectiveGradedOutcome(item),
      isAnswered: true,
      isFinal: true,
      isGraded: true
    }
  }

  if (gradingStatus === 'failed') {
    return {
      type: 'subjective',
      key: 'subjective-failed',
      label: '判分失败',
      tone: 'subjective-failed',
      chipTone: 'subjective-failed',
      scoreText: '',
      isAnswered: true,
      isFinal: false,
      isGraded: false
    }
  }

  return {
    type: 'subjective',
    key: 'subjective-pending',
    label: '判分中',
    tone: 'subjective-pending',
    chipTone: 'pending',
    scoreText: '',
    isAnswered: true,
    isFinal: false,
    isGraded: false
  }
}

export function resolveExamReviewOutcome(item = {}) {
  const questionType = normalizeQuestionType(item)
  if (questionType === 'blank') {
    return resolveBlankOutcome(item)
  }
  if (questionType === 'subjective') {
    return resolveSubjectiveOutcome(item)
  }
  if (questionType === 'choice') {
    return resolveChoiceOutcome(item)
  }
  return {
    type: 'unsupported',
    key: 'unsupported',
    label: '未支持题型',
    tone: 'subjective-failed',
    chipTone: 'subjective-failed',
    scoreText: '',
    isAnswered: false,
    isFinal: false,
    isGraded: false
  }
}
