import {
  compareQuestionById,
  normalizeQuestion,
  normalizeQuestionList
} from '../../../src/normalizers/questionNormalizer'

describe('questionNormalizer', () => {
  it('normalizes snake_case question payloads into the app model', () => {
    const normalized = normalizeQuestion({
      id: 8,
      question_uid: 'q-8',
      question_id: 12,
      year: 2024,
      type: 'subjective',
      subject_label: '数据结构',
      point_ids: ['DS-1', ''],
      correct_answer: 'B',
      reference_answer: '参考答案',
      sub_questions: [{ id: 1, stem: '说明原因' }]
    })

    expect(normalized).toMatchObject({
      dbId: 8,
      questionUid: 'q-8',
      questionNo: 12,
      id: 12,
      year: 2024,
      type: 'subjective',
      subjectLabel: '数据结构',
      pointIds: ['DS-1'],
      correctAnswer: 'B',
      referenceAnswer: '参考答案'
    })
    expect(normalized.subQuestions).toEqual([{ id: 1, stem: '说明原因' }])
  })

  it('filters invalid entries and keeps questions sortable by id', () => {
    const list = normalizeQuestionList([
      { id: 3, question_uid: 'q-3' },
      { id: 0, question_uid: 'q-0' },
      { id: 1, question_uid: 'q-1' }
    ])

    expect(list.map((item) => item.id)).toEqual([3, 1])
    expect([...list].sort(compareQuestionById).map((item) => item.id)).toEqual([1, 3])
  })
})
