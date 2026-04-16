import { resolveExamReviewOutcome } from '../../../src/utils/examReviewOutcome'

describe('exam review outcome', () => {
  it('resolves choice questions to correct or wrong, treating unanswered as wrong', () => {
    expect(
      resolveExamReviewOutcome({
        type: 'choice',
        selectedOption: 'B',
        correctAnswer: 'B'
      })
    ).toMatchObject({
      label: '正确',
      tone: 'correct'
    })

    expect(
      resolveExamReviewOutcome({
        type: 'choice',
        selectedOption: 'A',
        correctAnswer: 'B'
      })
    ).toMatchObject({
      label: '错误',
      tone: 'wrong'
    })

    expect(
      resolveExamReviewOutcome({
        type: 'choice',
        selectedOption: '',
        correctAnswer: 'B'
      })
    ).toMatchObject({
      label: '错误',
      tone: 'wrong',
      isAnswered: false
    })
  })

  it('shows empty subjective answers as unanswered regardless of grading status', () => {
    ;['graded', 'pending', 'failed'].forEach((gradingStatus) => {
      expect(
        resolveExamReviewOutcome({
          type: 'subjective',
          subjectiveAnswer: '   ',
          gradingStatus,
          scoreAwarded: 0,
          score: 8
        })
      ).toMatchObject({
        label: '未答',
        tone: 'unanswered',
        isAnswered: false
      })
    })
  })

  it('resolves graded subjective answers by score', () => {
    expect(
      resolveExamReviewOutcome({
        type: 'subjective',
        subjectiveAnswer: '完整作答',
        gradingStatus: 'graded',
        scoreAwarded: 8,
        score: 8
      })
    ).toMatchObject({
      label: '完全正确',
      tone: 'correct',
      scoreText: '8/8'
    })

    expect(
      resolveExamReviewOutcome({
        type: 'subjective',
        subjectiveAnswer: '部分作答',
        gradingStatus: 'graded',
        scoreAwarded: 4,
        score: 8
      })
    ).toMatchObject({
      label: '部分正确',
      tone: 'subjective-partial',
      scoreText: '4/8'
    })

    expect(
      resolveExamReviewOutcome({
        type: 'subjective',
        subjectiveAnswer: '偏离题意',
        gradingStatus: 'graded',
        scoreAwarded: 0,
        score: 8
      })
    ).toMatchObject({
      label: '错误',
      tone: 'wrong',
      scoreText: '0/8'
    })
  })

  it('keeps transient subjective grading states when an answer exists', () => {
    ;['pending', 'processing', 'not_applicable'].forEach((gradingStatus) => {
      expect(
        resolveExamReviewOutcome({
          type: 'subjective',
          subjectiveAnswer: '等待批改的作答',
          gradingStatus,
          score: 8
        })
      ).toMatchObject({
        label: '判分中',
        tone: 'subjective-pending',
        isFinal: false
      })
    })

    expect(
      resolveExamReviewOutcome({
        type: 'subjective',
        subjectiveAnswer: '批改失败的作答',
        gradingStatus: 'failed',
        score: 8
      })
    ).toMatchObject({
      label: '判分失败',
      tone: 'subjective-failed',
      isFinal: false
    })
  })

  it('resolves blank questions with rule-based match details', () => {
    expect(
      resolveExamReviewOutcome({
        type: 'blank',
        subjectiveAnswer: '0.500',
        scoreAwarded: 4,
        score: 4,
        gradingResult: {
          extension: {
            matchStatus: 'matched',
            matchedAnswer: '0.5'
          }
        }
      })
    ).toMatchObject({
      label: '正确',
      tone: 'correct',
      matchedAnswer: '0.5',
      scoreText: '4/4'
    })

    expect(
      resolveExamReviewOutcome({
        type: 'blank',
        subjectiveAnswer: '',
        scoreAwarded: 0,
        score: 4
      })
    ).toMatchObject({
      label: '未作答',
      tone: 'unanswered',
      isAnswered: false
    })
  })
})
