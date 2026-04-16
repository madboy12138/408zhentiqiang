import { getLearningSectionLabel } from '../constants/subjectConfig'
import { resolveQuestionUiType } from '@408zhentiqiang/frontend-shared/domain/question-taxonomy'

function normalizeQuestionOption(option) {
  return {
    key: String(option?.key || ''),
    text: String(option?.text || '')
  }
}

function normalizeSubQuestion(item) {
  return {
    id: Number(item?.id ?? 0),
    stem: String(item?.stem || '')
  }
}

function normalizeToken(value) {
  return String(value || '').trim()
}

export function normalizeQuestion(item) {
  const examCode = normalizeToken(item?.examCode)
  const answerType = normalizeToken(item?.answerType)
  const questionType = normalizeToken(item?.questionType)
  const questionTypeCode = normalizeToken(item?.questionTypeCode ?? questionType)
  const section = normalizeToken(item?.section)
  const sectionLabel = normalizeToken(item?.sectionLabel) || (examCode && section ? getLearningSectionLabel(examCode, section) : '')
  const uiType = resolveQuestionUiType({
    type: item?.type,
    answerType,
    questionType,
    questionTypeCode,
    resultViewKey: item?.resultViewKey,
    subjectiveAnswer: item?.subjectiveAnswer,
    subjectiveAnswerAttachment: item?.subjectiveAnswerAttachment
  })
  const gradingRubric = item?.gradingRubric ?? {}
  const rubricCorrectAnswer = normalizeToken(gradingRubric?.extension?.correctAnswer)
  const resolvedCorrectAnswer =
    normalizeToken(item?.correctAnswer) ||
    normalizeToken(item?.answer) ||
    rubricCorrectAnswer
  return {
    questionUid: String(item?.questionUid ?? ''),
    questionNo: Number(item?.questionId ?? 0),
    id: Number(item?.questionId ?? 0),
    questionId: Number(item?.questionId ?? item?.id ?? 0),
    examCode,
    year: Number(item?.year ?? 0),
    answerType,
    questionType,
    questionTypeCode,
    scorerKey: normalizeToken(item?.scorerKey),
    rubricTemplateKey: normalizeToken(item?.rubricTemplateKey),
    rubricVersion: normalizeToken(item?.rubricVersion),
    resultViewKey: normalizeToken(item?.resultViewKey),
    section,
    sectionLabel,
    type: uiType,
    subject: section,
    subjectLabel: sectionLabel,
    title: String(item?.title || ''),
    stem: String(item?.stem || ''),
    analysis: String(item?.analysis || ''),
    pointIds: Array.isArray(item?.pointIds)
      ? item.pointIds.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    options: Array.isArray(item?.options) ? item.options.map(normalizeQuestionOption) : [],
    answer: String(item?.answer || ''),
    correctAnswer: resolvedCorrectAnswer,
    referenceAnswer: String(item?.referenceAnswer ?? ''),
    subQuestions: Array.isArray(item?.subQuestions)
      ? item.subQuestions.map(normalizeSubQuestion)
      : [],
    orderNo: Number(item?.orderNo ?? 0),
    score: Number(item?.score ?? 0),
    gradingRubric
  }
}

export function compareQuestionById(left, right) {
  return Number(left?.id || 0) - Number(right?.id || 0)
}

export function normalizeQuestionList(items) {
  return (Array.isArray(items) ? items : [])
    .map(normalizeQuestion)
    .filter((item) => Number.isFinite(item.id) && item.id > 0)
}
