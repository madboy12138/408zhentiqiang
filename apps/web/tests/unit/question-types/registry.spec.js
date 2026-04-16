import {
  buildPracticeSubmission,
  buildResultCell,
  buildReviewViewModel,
  resolveQuestionAnswerStatus,
  shouldAutoCollectWrong,
  validatePracticeSubmission
} from '../../../src/question-types/registry'

describe('question type registry', () => {
  it('drives choice questions through submission, status, wrong-book and result helpers', () => {
    const question = {
      id: 1,
      questionUid: 'choice-1',
      type: 'choice',
      answer: 'B'
    }

    const wrongSubmission = buildPracticeSubmission(question, {
      selectedOption: 'a'
    })

    expect(wrongSubmission).toEqual({
      selectedOption: 'A',
      subjectiveAnswer: '',
      isCorrect: false
    })
    expect(validatePracticeSubmission(question, wrongSubmission)).toBe(true)
    expect(resolveQuestionAnswerStatus(question, wrongSubmission)).toBe('wrong')
    expect(shouldAutoCollectWrong(question, wrongSubmission)).toBe(true)
    expect(
      buildResultCell({
        ...question,
        selectedOption: 'A',
        correctAnswer: 'B'
      })
    ).toMatchObject({
      tone: 'wrong',
      label: '错误',
      section: 'objective'
    })

    const reviewModel = buildReviewViewModel({
      ...question,
      selectedOption: 'A',
      correctAnswer: 'B'
    })
    expect(reviewModel.answerSummaryValue).toBe('A')
    expect(reviewModel.headerChips).toEqual([
      { key: 'choice-outcome', text: '判定：错误', tone: 'wrong' },
      { key: 'correct-answer', text: '正确答案：B', tone: 'correct' }
    ])
  })

  it('validates subjective questions and builds review sections from registry hooks', () => {
    const question = {
      id: 2,
      questionUid: 'subjective-2',
      type: 'subjective',
      referenceAnswer: '标准解法',
      subQuestions: [{ id: 1, stem: '说明关键步骤' }]
    }

    const emptySubmission = buildPracticeSubmission(question, {
      subjectiveAnswer: '   '
    })
    expect(validatePracticeSubmission(question, emptySubmission)).toBe(false)
    expect(resolveQuestionAnswerStatus(question, emptySubmission)).toBe('unanswered')
    expect(shouldAutoCollectWrong(question, emptySubmission)).toBe(false)

    const submission = buildPracticeSubmission(question, {
      subjectiveAnswer: '  先分析，再求解  '
    })
    expect(submission).toEqual({
      selectedOption: '',
      subjectiveAnswer: '先分析，再求解',
      isCorrect: null
    })
    expect(validatePracticeSubmission(question, submission)).toBe(true)
    expect(resolveQuestionAnswerStatus(question, submission)).toBe('answered')
    expect(
      buildResultCell({
        ...question,
        subjectiveAnswer: '先分析，再求解'
      })
    ).toMatchObject({
      tone: 'subjective',
      label: '主观已作答',
      section: 'subjective'
    })

    const reviewModel = buildReviewViewModel({
      ...question,
      subjectiveAnswer: '先分析，再求解'
    })
    expect(reviewModel.answerSummaryValue).toBe('判分中')
    expect(reviewModel.contentSections.map((section) => section.key)).toEqual([
      'subjective-answer',
      'reference-answer'
    ])

    const gradedReviewModel = buildReviewViewModel({
      ...question,
      subjectiveAnswer: '先分析，再求解',
      gradingStatus: 'graded',
      scoreAwarded: 4,
      score: 8
    })
    expect(gradedReviewModel.answerSummaryValue).toBe('部分正确')
    expect(gradedReviewModel.headerChips).toEqual([
      { key: 'grading-score', text: '本题得分 4/8', tone: 'subjective-partial' }
    ])
  })

  it('treats subjective image attachments as answered and exposes OCR review sections', () => {
    const question = {
      id: 3,
      questionUid: 'subjective-image-3',
      type: 'subjective',
      referenceAnswer: '参考答案'
    }

    expect(
      buildResultCell({
        ...question,
        subjectiveAnswerMode: 'image',
        subjectiveAnswerAttachment: { url: 'http://test/image.png' },
        gradingStatus: 'pending'
      })
    ).toMatchObject({
      tone: 'subjective-pending',
      label: '待判分',
      section: 'subjective'
    })

    const reviewModel = buildReviewViewModel({
      ...question,
      subjectiveAnswerMode: 'image',
      subjectiveAnswerAttachment: { url: 'http://test/image.png', filename: 'image.png' },
      subjectiveOcrText: '识别后的作答',
      subjectiveOcrWarnings: ['第1行较模糊'],
      gradingStatus: 'processing'
    })

    expect(reviewModel.answerSummaryValue).toBe('判分中')
    expect(reviewModel.contentSections.map((section) => section.key)).toEqual([
      'subjective-answer',
      'subjective-answer-attachment',
      'subjective-ocr-text',
      'subjective-ocr-warnings',
      'reference-answer'
    ])
  })

  it('scores blank questions through normalized formula matching', () => {
    const question = {
      id: 4,
      questionUid: 'blank-4',
      type: 'blank',
      gradingRubric: {
        extension: {
          correctAnswer: '\\frac{1}{2}',
          acceptedAliases: ['0.5'],
          gradingNotes: '只做规则判分。'
        }
      }
    }

    const submission = buildPracticeSubmission(question, {
      subjectiveAnswer: '$\\dfrac{1.0}{2.00}$'
    })

    expect(submission).toEqual({
      selectedOption: '',
      subjectiveAnswer: '$\\dfrac{1.0}{2.00}$',
      isCorrect: true
    })
    expect(validatePracticeSubmission(question, submission)).toBe(true)
    expect(resolveQuestionAnswerStatus(question, submission)).toBe('correct')
    expect(shouldAutoCollectWrong(question, submission)).toBe(false)

    const resultCell = buildResultCell({
      ...question,
      subjectiveAnswer: '0.500',
      score: 4,
      scoreAwarded: 4,
      gradingResult: {
        extension: {
          acceptedAnswers: ['\\frac{1}{2}', '0.5'],
          matchStatus: 'matched',
          matchedAnswer: '0.5'
        }
      }
    })
    expect(resultCell).toMatchObject({
      tone: 'correct',
      label: '正确',
      section: 'objective'
    })

    const reviewModel = buildReviewViewModel({
      ...question,
      subjectiveAnswer: '0.500',
      score: 4,
      scoreAwarded: 4,
      gradingResult: {
        extension: {
          acceptedAnswers: ['\\frac{1}{2}', '0.5'],
          matchStatus: 'matched',
          matchedAnswer: '0.5'
        }
      }
    })

    expect(reviewModel.answerSummaryValue).toBe('正确')
    expect(reviewModel.headerChips).toEqual([
      { key: 'blank-outcome', text: '判定：正确', tone: 'correct' },
      { key: 'blank-score', text: '得分：4/4', tone: 'correct' },
      { key: 'blank-match', text: '命中：0.5', tone: 'correct' }
    ])
    expect(reviewModel.contentSections.map((section) => section.key)).toEqual([
      'blank-submitted-answer',
      'blank-correct-answer',
      'blank-accepted-aliases',
      'blank-grading-notes'
    ])
  })
})
