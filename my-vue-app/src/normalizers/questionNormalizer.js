function normalizeQuestionOption(option) {
  return {
    key: String(option?.key || option?.label || ''),
    text: String(option?.text || option?.content || '')
  }
}

function normalizeSubQuestion(item) {
  return {
    id: Number(item?.id ?? 0),
    stem: String(item?.stem || '')
  }
}

export function normalizeQuestion(item) {
  return {
    dbId: Number(item?.dbId ?? item?.id ?? 0),
    questionUid: String(item?.questionUid ?? item?.question_uid ?? ''),
    questionNo: Number(item?.questionId ?? item?.question_id ?? item?.id ?? 0),
    id: Number(item?.questionId ?? item?.question_id ?? item?.id ?? 0),
    year: Number(item?.year ?? 0),
    type: String(item?.type || 'choice'),
    subject: String(item?.subject || 'ds'),
    subjectLabel: String(item?.subjectLabel ?? item?.subject_label ?? ''),
    title: String(item?.title || ''),
    stem: String(item?.stem || ''),
    analysis: String(item?.analysis || ''),
    pointIds: Array.isArray(item?.pointIds)
      ? item.pointIds.map((value) => String(value || '').trim()).filter(Boolean)
      : Array.isArray(item?.point_ids)
        ? item.point_ids.map((value) => String(value || '').trim()).filter(Boolean)
        : [],
    options: Array.isArray(item?.options) ? item.options.map(normalizeQuestionOption) : [],
    answer: String(item?.answer || ''),
    correctAnswer: String(item?.correctAnswer ?? item?.correct_answer ?? item?.answer ?? ''),
    referenceAnswer: String(item?.referenceAnswer ?? item?.reference_answer ?? ''),
    subQuestions: Array.isArray(item?.subQuestions)
      ? item.subQuestions.map(normalizeSubQuestion)
      : Array.isArray(item?.sub_questions)
        ? item.sub_questions.map(normalizeSubQuestion)
        : [],
    orderNo: Number(item?.orderNo ?? item?.order_no ?? 0),
    score: Number(item?.score ?? 0)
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
