/**
 * usePracticeSession
 * 作答会话状态管理（选项、提交状态、解析显隐与题目状态更新）。
 */
import { reactive } from 'vue'
import { isUnseenQuestionStatus, isWeakQuestionStatus } from '../utils/questionStatus'
import { getQuestionIdentity, getQuestionKey } from '../utils/questionIdentity'
import { fetchAnswerSubmissions, fetchQuestionTags, submitAnswerRecord, upsertQuestionTag } from '../services/questionTagApi'

export function usePracticeSession(selectedYearRef, isLoggedInRef = null) {
  const questionStatus = reactive({})
  const choiceAnswers = reactive({})
  const submittedMap = reactive({})
  const analysisVisibleMap = reactive({})

  function resolveIdentity(input) {
    const identity = getQuestionIdentity(input, selectedYearRef.value)
    if (!identity.questionUid && (!identity.year || !identity.questionId)) {
      return null
    }
    return identity
  }

  function persistTag(input, tag) {
    const identity = resolveIdentity(input)
    if (!identity) return
    upsertQuestionTag({
      year: identity.year,
      questionId: identity.questionId,
      questionUid: identity.questionUid,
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
        const tag = String(item?.tag || '').trim()
        const key = getQuestionKey(item)
        if (!key || !tag) return
        questionStatus[key] = tag
      })
      submissionItems.forEach((item) => {
        const key = getQuestionKey(item)
        if (!key) return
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

  function questionKey(input) {
    return getQuestionKey(input, selectedYearRef.value)
  }

  function selectedOptionFor(input) {
    return choiceAnswers[questionKey(input)] || ''
  }

  function submittedFor(input) {
    return Boolean(submittedMap[questionKey(input)])
  }

  function analysisVisibleFor(input) {
    return Boolean(analysisVisibleMap[questionKey(input)])
  }

  function setChoiceFor(input, optionKey) {
    choiceAnswers[questionKey(input)] = optionKey
  }

  function setTagFor(question, tag, onMarkWrong) {
    const key = questionKey(question)
    if (!key) return
    questionStatus[key] = tag
    persistTag(question, tag)
    if (isWeakQuestionStatus(tag)) {
      onMarkWrong?.(question)
    }
  }

  function submitForQuestion(question, onMarkWrong) {
    if (!question) return false

    const key = questionKey(question)
    if (!key) return false
    const currentStatus = questionStatus[key]

    if (question.type === 'choice' && !choiceAnswers[key]) {
      return false
    }

    if (question.type === 'choice' && choiceAnswers[key] !== question.answer) {
      onMarkWrong?.(question)
    }

    const isUnseenStatus = isUnseenQuestionStatus(currentStatus)
    if (isUnseenStatus) {
      if (question.type === 'choice') {
        questionStatus[key] = choiceAnswers[key] === question.answer ? '熟练' : '不会'
      } else {
        questionStatus[key] = '模糊'
      }
      persistTag(question, questionStatus[key])
    } else if (
      question.type === 'choice' &&
      choiceAnswers[key] === question.answer &&
      isWeakQuestionStatus(currentStatus)
    ) {
      questionStatus[key] = '熟练'
      persistTag(question, questionStatus[key])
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

  function toggleAnalysisFor(input) {
    const key = questionKey(input)
    if (!key) return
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
