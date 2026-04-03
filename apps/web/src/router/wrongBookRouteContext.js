import { learningSubjectConfig } from '../constants/subjectConfig'

export const WRONG_BOOK_ALL_SUBJECT = 'all'

const allowedSubjects = new Set([
  WRONG_BOOK_ALL_SUBJECT,
  ...learningSubjectConfig.map((subject) => String(subject.key || '').trim()).filter(Boolean)
])

export function normalizeWrongBookSubject(input) {
  const normalized = String(input || '').trim()
  return allowedSubjects.has(normalized) ? normalized : WRONG_BOOK_ALL_SUBJECT
}

export function isWrongBookRoute(route) {
  return route?.name === 'wrong-book' || route?.name === 'wrong-book-review'
}

export function buildWrongBookLocation(subject = WRONG_BOOK_ALL_SUBJECT) {
  const normalizedSubject = normalizeWrongBookSubject(subject)
  return {
    path: '/wrong-book',
    query: normalizedSubject === WRONG_BOOK_ALL_SUBJECT ? {} : { subject: normalizedSubject }
  }
}

export function buildWrongBookReviewLocation({ subject = WRONG_BOOK_ALL_SUBJECT, questionUid = '' } = {}) {
  const normalizedSubject = normalizeWrongBookSubject(subject)
  const normalizedQuestionUid = String(questionUid || '').trim()

  return {
    path: '/wrong-book/review',
    query: {
      ...(normalizedSubject === WRONG_BOOK_ALL_SUBJECT ? {} : { subject: normalizedSubject }),
      ...(normalizedQuestionUid ? { questionUid: normalizedQuestionUid } : {})
    }
  }
}
