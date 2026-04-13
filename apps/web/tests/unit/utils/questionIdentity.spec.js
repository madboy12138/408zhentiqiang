import { describe, expect, it } from 'vitest'

import { buildQuestionNavEntry, getQuestionIdentity } from '../../../src/utils/questionIdentity'

describe('getQuestionIdentity', () => {
  it('reads camelCase identity fields', () => {
    expect(
      getQuestionIdentity({
        questionUid: 'q-identity-1',
        year: 2025,
        questionId: 18
      })
    ).toEqual({
      questionUid: 'q-identity-1',
      year: 2025,
      questionId: 18
    })
  })

  it('no longer accepts snake_case identity fields', () => {
    expect(
      getQuestionIdentity({
        question_uid: 'legacy-question',
        year: 2025,
        question_id: 18
      })
    ).toEqual({
      questionUid: '',
      year: 2025,
      questionId: null
    })
  })
})

describe('buildQuestionNavEntry', () => {
  it('keeps camelCase navigation identity', () => {
    expect(buildQuestionNavEntry({ questionUid: 'q-nav', year: 2024, questionId: 6 })).toEqual({
      questionUid: 'q-nav',
      year: 2024,
      id: 6,
      questionId: 6
    })
  })
})
