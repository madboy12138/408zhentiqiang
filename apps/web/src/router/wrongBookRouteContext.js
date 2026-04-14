import { getLearningSectionConfig } from '../constants/subjectConfig'
import { buildExamScopedQuery, normalizeExamCode } from './examRouteContext'

export const WRONG_BOOK_ALL_SUBJECT = 'all'

function resolveWrongBookArgs(subjectOrOptions = WRONG_BOOK_ALL_SUBJECT, examCode = '') {
  if (subjectOrOptions && typeof subjectOrOptions === 'object' && !Array.isArray(subjectOrOptions)) {
    return {
      examCode: normalizeExamCode(subjectOrOptions.examCode ?? subjectOrOptions.exam),
      subject: subjectOrOptions.section ?? subjectOrOptions.subject ?? WRONG_BOOK_ALL_SUBJECT,
      questionUid: subjectOrOptions.questionUid || ''
    }
  }

  return {
    examCode: normalizeExamCode(examCode),
    subject: subjectOrOptions,
    questionUid: ''
  }
}

export function normalizeWrongBookSubject(input, examCode = '') {
  const normalizedExamCode = normalizeExamCode(examCode)
  const allowedSubjects = new Set([
    WRONG_BOOK_ALL_SUBJECT,
    ...getLearningSectionConfig(normalizedExamCode)
      .map((subject) => String(subject.key || '').trim())
      .filter(Boolean)
  ])
  const normalized = String(Array.isArray(input) ? input[0] : input || '').trim()
  return allowedSubjects.has(normalized) ? normalized : WRONG_BOOK_ALL_SUBJECT
}

export function isWrongBookRoute(route) {
  return route?.name === 'wrong-book' || route?.name === 'wrong-book-review'
}

export function buildWrongBookLocation(subjectOrOptions = WRONG_BOOK_ALL_SUBJECT, examCode = '') {
  const resolved = resolveWrongBookArgs(subjectOrOptions, examCode)
  const normalizedSubject = normalizeWrongBookSubject(resolved.subject, resolved.examCode)
  return {
    path: '/wrong-book',
    query: buildExamScopedQuery(
      resolved.examCode,
      normalizedSubject === WRONG_BOOK_ALL_SUBJECT ? {} : { section: normalizedSubject }
    )
  }
}

export function buildWrongBookReviewLocation(options = {}) {
  const resolved = resolveWrongBookArgs(options)
  const normalizedSubject = normalizeWrongBookSubject(resolved.subject, resolved.examCode)
  const normalizedQuestionUid = String(resolved.questionUid || '').trim()

  return {
    path: '/wrong-book/review',
    query: buildExamScopedQuery(resolved.examCode, {
      ...(normalizedSubject === WRONG_BOOK_ALL_SUBJECT ? {} : { section: normalizedSubject }),
      ...(normalizedQuestionUid ? { questionUid: normalizedQuestionUid } : {})
    })
  }
}
