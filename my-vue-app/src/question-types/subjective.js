import { resolveSubmissionStatus } from '../utils/questionStatus'

export const subjectiveQuestionType = {
  type: 'subjective',
  label: '主观题',
  guideStatIcon: 'note',
  specialPracticeGroup: 'subjective',
  answerCardSection: 'subjective',
  answerInputMode: 'text',
  practiceComponent: 'QuestionDrawerSubjectivePanel',
  examComponent: 'ExamSubjectivePanel',
  reviewComponent: 'SubjectiveReviewPanel',
  isAnswered(answer = {}) {
    return Boolean(String(answer?.subjectiveAnswer || '').trim())
  },
  serializeSubmission(question, state = {}) {
    return {
      selectedOption: '',
      subjectiveAnswer: String(state?.subjectiveAnswer || '').trim(),
      isCorrect: null
    }
  },
  validateSubmission(submission = {}) {
    return Boolean(String(submission?.subjectiveAnswer || '').trim())
  },
  resolveStatus(question, answer = {}) {
    const submission = this.serializeSubmission(question, answer)
    return resolveSubmissionStatus({
      questionType: 'subjective',
      selectedOption: '',
      subjectiveAnswer: submission.subjectiveAnswer
    })
  },
  shouldAutoCollectWrong() {
    return false
  },
  buildResultCell(item = {}) {
    const hasAnswer = Boolean(String(item?.subjectiveAnswer || '').trim())
    if (hasAnswer) {
      return {
        tone: 'subjective',
        label: '主观已作答',
        description: '主观题已填写作答',
        section: 'subjective'
      }
    }
    return {
      tone: 'unanswered',
      label: '未作答',
      description: '主观题未作答',
      section: 'subjective'
    }
  },
  buildReviewModel(item = {}) {
    const subjectiveAnswer = String(item?.subjectiveAnswer || '').trim()
    const referenceAnswer = String(item?.referenceAnswer || '').trim()
    const subQuestions = Array.isArray(item?.subQuestions) ? item.subQuestions : []
    return {
      answerSummaryLabel: '作答状态',
      answerSummaryValue: subjectiveAnswer ? '已作答' : '未作答',
      correctAnswer: referenceAnswer,
      headerChips: [],
      contentSections: [
        ...(subQuestions.length
          ? [{ key: 'sub-questions', title: '小问', kind: 'sub-questions', items: subQuestions }]
          : []),
        {
          key: 'subjective-answer',
          title: '你的作答',
          kind: 'text',
          value: subjectiveAnswer,
          emptyText: '这道主观题在考试中还没有填写作答内容。'
        },
        ...(referenceAnswer
          ? [{ key: 'reference-answer', title: '参考答案', kind: 'markdown', value: referenceAnswer }]
          : [])
      ]
    }
  }
}
