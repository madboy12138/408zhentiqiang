import {
  compareQuestionById,
  normalizeQuestion,
  normalizeQuestionList
} from '../../../src/normalizers/questionNormalizer'

describe('questionNormalizer', () => {
  it('normalizes camelCase question payloads into the app model', () => {
    const normalized = normalizeQuestion({
      questionUid: 'q-8',
      questionId: 12,
      year: 2024,
      type: 'subjective',
      examCode: '408',
      section: 'ds',
      pointIds: ['DS-1', ''],
      options: [{ key: 'A', text: '当前选项', label: '旧选项', content: '旧内容' }],
      correctAnswer: 'B',
      referenceAnswer: '参考答案',
      subQuestions: [{ id: 1, stem: '说明原因' }]
    })

    expect(normalized).toMatchObject({
      questionUid: 'q-8',
      questionNo: 12,
      id: 12,
      year: 2024,
      type: 'subjective',
      section: 'ds',
      sectionLabel: '数据结构',
      subjectLabel: '数据结构',
      pointIds: ['DS-1'],
      correctAnswer: 'B',
      referenceAnswer: '参考答案'
    })
    expect(normalized.subQuestions).toEqual([{ id: 1, stem: '说明原因' }])
    expect(normalized.options).toEqual([{ key: 'A', text: '当前选项' }])
  })

  it('no longer maps legacy snake_case fields', () => {
    const normalized = normalizeQuestion({
      exam_code: '408',
      answer_type: 'structured_text',
      question_type: 'comprehensive',
      question_uid: 'q-8',
      question_id: 12,
      section: 'ds',
      point_ids: ['DS-1'],
      options: [{ label: 'A', content: '旧选项' }],
      correct_answer: 'B',
      reference_answer: '参考答案',
      sub_questions: [{ id: 1, stem: '说明原因' }]
    })

    expect(normalized.questionUid).toBe('')
    expect(normalized.questionNo).toBe(0)
    expect(normalized.id).toBe(0)
    expect(normalized.examCode).toBe('')
    expect(normalized.answerType).toBe('')
    expect(normalized.questionType).toBe('')
    expect(normalized.section).toBe('ds')
    expect(normalized.sectionLabel).toBe('')
    expect(normalized.pointIds).toEqual([])
    expect(normalized.options).toEqual([{ key: '', text: '' }])
    expect(normalized.correctAnswer).toBe('')
    expect(normalized.referenceAnswer).toBe('')
    expect(normalized.subQuestions).toEqual([])
  })

  it('filters invalid entries and keeps questions sortable by id', () => {
    const list = normalizeQuestionList([
      { questionId: 3, questionUid: 'q-3' },
      { questionId: 0, questionUid: 'q-0' },
      { questionId: 1, questionUid: 'q-1' }
    ])

    expect(list.map((item) => item.id)).toEqual([3, 1])
    expect([...list].sort(compareQuestionById).map((item) => item.id)).toEqual([1, 3])
  })

  it('maps 333 sections to localized labels', () => {
    const normalized = normalizeQuestion({
      examCode: '333',
      questionUid: 'q-333-31',
      questionId: 31,
      year: 2026,
      answerType: 'structured_text',
      questionType: 'comprehensive',
      section: 'principles',
      pointIds: ['333-EP-4-1']
    })

    expect(normalized).toMatchObject({
      examCode: '333',
      type: 'subjective',
      section: 'principles',
      sectionLabel: '教育学原理',
      subjectLabel: '教育学原理',
      pointIds: ['333-EP-4-1']
    })
  })
})
