/**
 * usePracticeSession
 * 作答会话状态管理（选项、提交状态、解析显隐与题目状态更新）。
 */
import { reactive } from 'vue'
import { isUnseenQuestionStatus, isWeakQuestionStatus } from '../utils/questionStatus'
import { fetchAnswerSubmissions, fetchQuestionTags, submitAnswerRecord, upsertQuestionTag } from '../services/questionTagApi'

export function usePracticeSession(selectedYearRef, isLoggedInRef = null) {
  const questionStatus = reactive({})
  const choiceAnswers = reactive({})
  const submittedMap = reactive({})
  const analysisVisibleMap = reactive({})

  function parseYearAndQuestionId(key) {
    const [yearText, questionIdText] = String(key).split('-')
    const year = Number(yearText)
    const questionId = Number(questionIdText)
    if (!Number.isFinite(year) || !Number.isFinite(questionId) || year <= 0 || questionId <= 0) {
      return null
    }
    return { year, questionId }
  }

  function persistTagByKey(key, tag) {
    const parsed = parseYearAndQuestionId(key)
    if (!parsed) return
    upsertQuestionTag({
      year: parsed.year,
      questionId: parsed.questionId,
      tag
    }).catch(() => {})
  }

  function resetQuestionStatus() {
    Object.keys(questionStatus).forEach((key) => {
      delete questionStatus[key]
    })
    Object.keys(choiceAnswers).forEach((key) => {
      delete choiceAnswers[key]
    })
    Object.keys(submittedMap).forEach((key) => {
      delete submittedMap[key]
    })
    Object.keys(analysisVisibleMap).forEach((key) => {
      delete analysisVisibleMap[key]
    })
  }

  async function syncQuestionStatusFromServer() {
    try {
      const [tagItems, submissionItems] = await Promise.all([
        fetchQuestionTags(),
        fetchAnswerSubmissions()
      ])
      resetQuestionStatus()
      tagItems.forEach((item) => {
        const year = Number(item?.year)
        const questionId = Number(item?.questionId)
        const tag = String(item?.tag || '').trim()
        if (!Number.isFinite(year) || !Number.isFinite(questionId) || !tag) return
        questionStatus[`${year}-${questionId}`] = tag
      })
      submissionItems.forEach((item) => {
        const year = Number(item?.year)
        const questionId = Number(item?.questionId)
        if (!Number.isFinite(year) || !Number.isFinite(questionId)) return
        const key = `${year}-${questionId}`
        submittedMap[key] = true

        const selectedOption = String(item?.selectedOption || '').trim()
        if (selectedOption) {
          choiceAnswers[key] = selectedOption
        }
      })
    } catch {
      resetQuestionStatus()
    }
  }

  function questionKey(questionId) {
    return `${selectedYearRef.value}-${questionId}`
  }

  function selectedOptionFor(questionId) {
    return choiceAnswers[questionKey(questionId)] || ''
  }

  function submittedFor(questionId) {
    return Boolean(submittedMap[questionKey(questionId)])
  }

  function analysisVisibleFor(questionId) {
    return Boolean(analysisVisibleMap[questionKey(questionId)])
  }

  function setChoiceFor(questionId, optionKey) {
    choiceAnswers[questionKey(questionId)] = optionKey
  }

  function setTagFor(questionId, tag, onMarkWrong) {
    const key = questionKey(questionId)
    questionStatus[key] = tag
    persistTagByKey(key, tag)
    if (isWeakQuestionStatus(tag)) {
      onMarkWrong?.(key)
    }
  }

  function submitForQuestion(question, onMarkWrong) {
    if (!question) return false

    const key = questionKey(question.id)
    const currentStatus = questionStatus[key]

    if (question.type === 'choice' && !choiceAnswers[key]) {
      return false
    }

    if (question.type === 'choice' && choiceAnswers[key] !== question.answer) {
      onMarkWrong?.(key)
    }

    const isUnseenStatus = isUnseenQuestionStatus(currentStatus)
    if (isUnseenStatus) {
      if (question.type === 'choice') {
        questionStatus[key] = choiceAnswers[key] === question.answer ? '熟练' : '不会'
      } else {
        questionStatus[key] = '模糊'
      }
      persistTagByKey(key, questionStatus[key])
    } else if (
      question.type === 'choice' &&
      choiceAnswers[key] === question.answer &&
      isWeakQuestionStatus(currentStatus)
    ) {
      questionStatus[key] = '熟练'
      persistTagByKey(key, questionStatus[key])
    }

    submittedMap[key] = true
    analysisVisibleMap[key] = true

    if (isLoggedInRef?.value) {
      submitAnswerRecord({
        year: Number(question.year || selectedYearRef.value),
        questionId: question.id,
        questionUid: question.questionUid || '',
        selectedOption: question.type === 'choice' ? choiceAnswers[key] || '' : '',
        subjectiveAnswer: ''
      }).catch(() => {})
    }

    return true
  }

  function toggleAnalysisFor(questionId) {
    const key = questionKey(questionId)
    analysisVisibleMap[key] = !analysisVisibleMap[key]
  }

  return {
    questionStatus,
    choiceAnswers,
    submittedMap,
    questionKey,
    selectedOptionFor,
    submittedFor,
    analysisVisibleFor,
    setChoiceFor,
    setTagFor,
    submitForQuestion,
    toggleAnalysisFor,
    syncQuestionStatusFromServer,
    resetQuestionStatus
  }
}
