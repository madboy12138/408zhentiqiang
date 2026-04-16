import { scoreBlankFormulaSubmission } from '@408zhentiqiang/frontend-shared/formula'
import { resolveSubmissionStatus } from '../utils/questionStatus'
import { resolveExamReviewOutcome } from '../utils/examReviewOutcome'

function normalizeToken(value) {
  return String(value || '').trim()
}

function unwrapFormula(value) {
  let text = normalizeToken(value)
  let changed = true

  while (changed && text) {
    changed = false
    if ((text.startsWith('$$') && text.endsWith('$$')) || (text.startsWith('\\[') && text.endsWith('\\]'))) {
      text = text.slice(2, -2).trim()
      changed = true
      continue
    }
    if ((text.startsWith('$') && text.endsWith('$')) || (text.startsWith('\\(') && text.endsWith('\\)'))) {
      text = text.startsWith('$') ? text.slice(1, -1).trim() : text.slice(2, -2).trim()
      changed = true
    }
  }

  return text
}

function wrapFormulaMarkdown(value) {
  const text = unwrapFormula(value)
  return text ? `$$${text}$$` : ''
}

function buildAcceptedAnswers(item = {}) {
  const gradingResultAnswers = Array.isArray(item?.gradingResult?.extension?.acceptedAnswers)
    ? item.gradingResult.extension.acceptedAnswers
    : []
  if (gradingResultAnswers.length) {
    return gradingResultAnswers.map((answer) => normalizeToken(answer)).filter(Boolean)
  }

  const extension = item?.gradingRubric?.extension || {}
  const answers = [extension.correctAnswer, ...(Array.isArray(extension.acceptedAliases) ? extension.acceptedAliases : [])]
  return answers
    .map((answer) => normalizeToken(answer))
    .filter((answer, index, list) => answer && list.indexOf(answer) === index)
}

export const blankQuestionType = {
  type: 'blank',
  label: '填空题',
  guideStatIcon: 'choice',
  specialPracticeGroup: 'blank',
  answerCardSection: 'objective',
  answerInputMode: 'formula',
  practiceComponent: 'QuestionDrawerBlankPanel',
  examComponent: 'ExamBlankPanel',
  reviewComponent: 'SubjectiveReviewPanel',
  isAnswered(answer = {}) {
    return Boolean(String(answer?.subjectiveAnswer || '').trim())
  },
  serializeSubmission(question, state = {}) {
    const subjectiveAnswer = String(state?.subjectiveAnswer || '').trim()
    const scoring = scoreBlankFormulaSubmission(subjectiveAnswer, question?.gradingRubric?.extension || {})
    return {
      selectedOption: '',
      subjectiveAnswer,
      isCorrect: subjectiveAnswer ? scoring.isCorrect : null
    }
  },
  validateSubmission(submission = {}) {
    return Boolean(String(submission?.subjectiveAnswer || '').trim())
  },
  resolveStatus(question, answer = {}) {
    const submission = this.serializeSubmission(question, answer)
    const resolvedCorrectness =
      typeof answer?.isCorrect === 'boolean' ? answer.isCorrect : submission.isCorrect
    return resolveSubmissionStatus({
      questionType: 'blank',
      isCorrect: resolvedCorrectness,
      subjectiveAnswer: submission.subjectiveAnswer
    })
  },
  shouldAutoCollectWrong(submission = {}) {
    return submission?.isCorrect === false
  },
  buildResultCell(item = {}) {
    const outcome = resolveExamReviewOutcome({
      ...item,
      type: 'blank'
    })
    return {
      tone: outcome.tone,
      label: outcome.label,
      description: outcome.summary,
      section: 'objective'
    }
  },
  buildReviewModel(item = {}) {
    const subjectiveAnswer = normalizeToken(item?.subjectiveAnswer)
    const acceptedAnswers = buildAcceptedAnswers(item)
    const correctAnswer = normalizeToken(item?.correctAnswer || acceptedAnswers[0] || '')
    const outcome = resolveExamReviewOutcome({
      ...item,
      type: 'blank'
    })

    return {
      answerSummaryLabel: '判定',
      answerSummaryValue: outcome.label,
      correctAnswer,
      headerChips: [
        { key: 'blank-outcome', text: `判定：${outcome.label}`, tone: outcome.chipTone },
        ...(outcome.scoreText ? [{ key: 'blank-score', text: `得分：${outcome.scoreText}`, tone: outcome.chipTone }] : []),
        ...(outcome.matchedAnswer ? [{ key: 'blank-match', text: `命中：${outcome.matchedAnswer}`, tone: 'correct' }] : [])
      ],
      contentSections: [
        subjectiveAnswer
          ? {
              key: 'blank-submitted-answer',
              title: '你的答案',
              kind: 'markdown',
              value: wrapFormulaMarkdown(subjectiveAnswer)
            }
          : {
              key: 'blank-submitted-answer',
              title: '你的答案',
              kind: 'text',
              value: '',
              emptyText: '这道填空题在考试中还没有填写答案。'
            },
        ...(correctAnswer
          ? [{
              key: 'blank-correct-answer',
              title: '标准答案',
              kind: 'markdown',
              value: wrapFormulaMarkdown(correctAnswer)
            }]
          : []),
        ...(acceptedAnswers.length > 1
          ? [{
              key: 'blank-accepted-aliases',
              title: '等价答案',
              kind: 'markdown',
              value: acceptedAnswers.slice(1).map((answer) => wrapFormulaMarkdown(answer)).join('\n\n')
            }]
          : []),
        ...(normalizeToken(item?.gradingRubric?.extension?.gradingNotes)
          ? [{
              key: 'blank-grading-notes',
              title: '判分说明',
              kind: 'text',
              value: normalizeToken(item?.gradingRubric?.extension?.gradingNotes)
            }]
          : [])
      ]
    }
  }
}
