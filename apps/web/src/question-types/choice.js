import { resolveSubmissionStatus } from '../utils/questionStatus'
import { resolveExamReviewOutcome } from '../utils/examReviewOutcome'

export const choiceQuestionType = {
  type: 'choice',
  label: '选择题',
  guideStatIcon: 'choice',
  specialPracticeGroup: 'choice',
  answerCardSection: 'objective',
  answerInputMode: 'selection',
  practiceComponent: 'QuestionDrawerChoicePanel',
  examComponent: 'ExamChoicePanel',
  reviewComponent: 'ChoiceReviewPanel',
  isAnswered(answer = {}) {
    return Boolean(String(answer?.selectedOption || '').trim())
  },
  serializeSubmission(question, state = {}) {
    const selectedOption = String(state?.selectedOption || '').trim().toUpperCase()
    return {
      selectedOption,
      subjectiveAnswer: '',
      isCorrect: selectedOption ? selectedOption === String(question?.answer || '').trim().toUpperCase() : null
    }
  },
  validateSubmission(submission = {}) {
    return Boolean(String(submission?.selectedOption || '').trim())
  },
  resolveStatus(question, answer = {}) {
    const submission = this.serializeSubmission(question, answer)
    const resolvedCorrectness =
      typeof answer?.isCorrect === 'boolean' ? answer.isCorrect : submission.isCorrect
    return resolveSubmissionStatus({
      questionType: 'choice',
      isCorrect: resolvedCorrectness,
      selectedOption: submission.selectedOption,
      subjectiveAnswer: ''
    })
  },
  shouldAutoCollectWrong(submission = {}) {
    return submission?.isCorrect === false
  },
  buildResultCell(item = {}) {
    const selectedOption = String(item?.selectedOption || '').trim().toUpperCase()
    const correctAnswer = String(item?.correctAnswer || item?.answer || '').trim().toUpperCase()
    if (!selectedOption) {
      return {
        tone: 'unanswered',
        label: '未作答',
        description: '客观题未作答',
        section: 'objective'
      }
    }
    if (selectedOption === correctAnswer) {
      return {
        tone: 'correct',
        label: '正确',
        description: '客观题答对',
        section: 'objective'
      }
    }
    return {
      tone: 'wrong',
      label: '错误',
      description: '客观题答错',
      section: 'objective'
    }
  },
  buildReviewModel(item = {}) {
    const selectedOption = String(item?.selectedOption || '').trim() || '未作答'
    const correctAnswer = String(item?.correctAnswer || item?.answer || '').trim()
    const outcome = resolveExamReviewOutcome({
      ...item,
      type: 'choice'
    })
    return {
      answerSummaryLabel: '你的答案',
      answerSummaryValue: selectedOption,
      correctAnswer,
      headerChips: [
        { key: 'choice-outcome', text: `判定：${outcome.label}`, tone: outcome.chipTone },
        ...(correctAnswer
          ? [{ key: 'correct-answer', text: `正确答案：${correctAnswer}`, tone: 'correct' }]
          : [])
      ],
      contentSections: []
    }
  }
}
