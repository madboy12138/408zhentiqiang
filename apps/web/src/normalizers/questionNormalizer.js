import { getLearningSectionLabel } from '../constants/subjectConfig'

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

function normalizeAnswerType(value) {
  return normalizeToken(value).toLowerCase()
}

function normalizeLegacyQuestionType(answerType, explicitType) {
  const normalizedAnswerType = normalizeAnswerType(answerType)
  if (normalizedAnswerType === 'structured_text') return 'subjective'
  if (normalizedAnswerType === 'single_choice' || normalizedAnswerType === 'multiple_choice') return 'choice'

  const normalizedExplicitType = normalizeToken(explicitType).toLowerCase()
  if (normalizedExplicitType === 'choice' || normalizedExplicitType === 'subjective') {
    return normalizedExplicitType
  }
  return 'unsupported'
}

export function normalizeQuestion(item) {
  const examCode = normalizeToken(item?.examCode ?? item?.exam_code)
  const answerType = normalizeToken(item?.answerType ?? item?.answer_type)
  const questionType = normalizeToken(item?.questionType ?? item?.question_type)
  const questionTypeCode = normalizeToken(item?.questionTypeCode ?? questionType)
  const section = normalizeToken(item?.section ?? item?.subject)
  const sectionLabel = section
    ? getLearningSectionLabel(examCode, section)
    : normalizeToken(item?.subjectLabel)
  const legacyType = normalizeLegacyQuestionType(answerType, item?.type)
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
    type: legacyType,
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
    correctAnswer: String(item?.correctAnswer ?? item?.answer ?? ''),
    referenceAnswer: String(item?.referenceAnswer ?? ''),
    subQuestions: Array.isArray(item?.subQuestions)
      ? item.subQuestions.map(normalizeSubQuestion)
      : [],
    orderNo: Number(item?.orderNo ?? 0),
    score: Number(item?.score ?? 0),
    gradingRubric: item?.gradingRubric ?? item?.grading_rubric ?? {}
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
