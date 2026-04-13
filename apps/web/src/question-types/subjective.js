import { resolveSubmissionStatus } from '../utils/questionStatus'
import { resolveExamReviewOutcome } from '../utils/examReviewOutcome'

function normalizeGradingStatus(item = {}) {
  return String(item?.gradingStatus || item?.subjectiveGradingStatus || 'not_applicable')
}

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
    const mode = String(answer?.subjectiveAnswerMode || 'text')
    if (mode === 'image') {
      return Boolean(String(answer?.subjectiveAnswerAttachment?.url || '').trim())
    }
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
    const hasAnswer = Boolean(
      String(item?.subjectiveAnswer || '').trim() ||
      String(item?.subjectiveAnswerAttachment?.url || '').trim()
    )
    const gradingStatus = normalizeGradingStatus(item)
    const scoreAwarded = Number(item?.scoreAwarded ?? 0)
    const totalScore = Number(item?.score ?? 0)

    if (gradingStatus === 'graded') {
      return {
        tone: 'subjective-graded',
        label: totalScore > 0 ? `${scoreAwarded}/${totalScore}` : '已判分',
        description: item?.gradingSummary || '主观题已完成自动判分',
        section: 'subjective'
      }
    }
    if (gradingStatus === 'failed') {
      return {
        tone: 'subjective-failed',
        label: '判分失败',
        description: item?.gradingSummary || item?.gradingError || '主观题自动判分失败',
        section: 'subjective'
      }
    }
    if (gradingStatus === 'processing' || gradingStatus === 'pending') {
      return {
        tone: 'subjective-pending',
        label: gradingStatus === 'processing' ? '判分中' : '待判分',
        description: hasAnswer ? '主观题作答已提交，正在等待自动判分结果' : '主观题未作答，等待自动判分完成',
        section: 'subjective'
      }
    }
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
    const subjectiveOcrText = String(item?.subjectiveOcrText || '').trim()
    const subjectiveOcrStatus = String(item?.subjectiveOcrStatus || 'not_applicable')
    const subjectiveOcrWarnings = Array.isArray(item?.subjectiveOcrWarnings) ? item.subjectiveOcrWarnings : []
    const subjectiveOcrError = String(item?.subjectiveOcrError || '').trim()
    const subjectiveAnswerAttachment = item?.subjectiveAnswerAttachment?.url
      ? {
          url: String(item.subjectiveAnswerAttachment.url || ''),
          filename: String(item.subjectiveAnswerAttachment.filename || '')
        }
      : null
    const referenceAnswer = String(item?.referenceAnswer || '').trim()
    const outcome = resolveExamReviewOutcome({
      ...item,
      type: 'subjective'
    })

    return {
      answerSummaryLabel: '当前状态',
      answerSummaryValue: outcome.label,
      correctAnswer: referenceAnswer,
      headerChips: [
        ...(outcome.isGraded && outcome.scoreText
          ? [{ key: 'grading-score', text: `本题得分 ${outcome.scoreText}`, tone: outcome.chipTone }]
          : [])
      ],
      contentSections: [
        {
          key: 'subjective-answer',
          title: item?.subjectiveAnswerMode === 'image' ? '文本作答' : '你的作答',
          kind: 'text',
          value: subjectiveAnswer,
          emptyText: item?.subjectiveAnswerMode === 'image'
            ? '本题使用图片作答，判分依据以下方识别稿为准。'
            : '这道主观题在考试中还没有填写作答内容。'
        },
        ...(subjectiveAnswerAttachment
          ? [{
              key: 'subjective-answer-attachment',
              title: '作答图片',
              kind: 'image',
              value: subjectiveAnswerAttachment.url,
              filename: subjectiveAnswerAttachment.filename
            }]
          : []),
        ...(item?.subjectiveAnswerMode === 'image'
          ? [{
              key: 'subjective-ocr-text',
              title: '图片识别稿',
              kind: 'text',
              value: subjectiveOcrText,
              emptyText: subjectiveOcrStatus === 'failed'
                ? subjectiveOcrError || '图片识别失败，暂不能自动判分。'
                : '图片识别结果生成后会显示在这里。'
            }]
          : []),
        ...(subjectiveOcrWarnings.length
          ? [{
              key: 'subjective-ocr-warnings',
              title: '识别提示',
              kind: 'list',
              value: subjectiveOcrWarnings
            }]
          : []),
        ...(referenceAnswer
          ? [{ key: 'reference-answer', title: '参考答案', kind: 'markdown', value: referenceAnswer }]
          : [])
      ]
    }
  }
}
