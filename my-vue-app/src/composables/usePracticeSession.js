/**
 * usePracticeSession
 * 作答会话状态管理（选项、提交状态、解析显隐与题目状态更新）。
 */
import { reactive } from 'vue'
import { resolveSubmissionStatus } from '../utils/questionStatus'
import { getQuestionKey } from '../utils/questionIdentity'
import { fetchAnswerSubmissions, submitAnswerRecord } from '../services/questionTagApi'

const SUBJECTIVE_DRAFT_STORAGE_KEY = 'question.subjective-drafts.v1'

function readStoredSubjectiveDrafts() {
  if (typeof window === 'undefined') return {}
  try {
    const raw = localStorage.getItem(SUBJECTIVE_DRAFT_STORAGE_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return {}

    return Object.fromEntries(
      Object.entries(parsed)
        .map(([key, value]) => [String(key || '').trim(), String(value || '')])
        .filter(([key, value]) => key && value.length > 0)
    )
  } catch {
    return {}
  }
}

export function usePracticeSession(selectedYearRef, isLoggedInRef = null) {
  const questionStatus = reactive({})
  const choiceAnswers = reactive({})
  const submittedMap = reactive({})
  const analysisVisibleMap = reactive({})
  const subjectiveDraftMap = reactive(readStoredSubjectiveDrafts())
  const subjectiveAnswerMap = reactive({})
  const submissionMetaMap = reactive({})

  function clearReactiveMap(targetMap) {
    Object.keys(targetMap).forEach((key) => {
      delete targetMap[key]
    })
  }

  function persistSubjectiveDrafts() {
    if (typeof window === 'undefined') return

    const snapshot = Object.fromEntries(
      Object.entries(subjectiveDraftMap)
        .map(([key, value]) => [String(key || '').trim(), String(value || '')])
        .filter(([key, value]) => key && value.length > 0)
    )

    try {
      if (!Object.keys(snapshot).length) {
        localStorage.removeItem(SUBJECTIVE_DRAFT_STORAGE_KEY)
        return
      }

      localStorage.setItem(SUBJECTIVE_DRAFT_STORAGE_KEY, JSON.stringify(snapshot))
    } catch {
      // Ignore storage write failures so answering still works.
    }
  }

  function clearRemotePracticeState() {
    clearReactiveMap(questionStatus)
    clearReactiveMap(choiceAnswers)
    clearReactiveMap(submittedMap)
    clearReactiveMap(analysisVisibleMap)
    clearReactiveMap(subjectiveAnswerMap)
    clearReactiveMap(submissionMetaMap)
  }

  function clearSubjectiveDrafts() {
    clearReactiveMap(subjectiveDraftMap)
    persistSubjectiveDrafts()
  }

  function resetQuestionStatus(options = {}) {
    const { preserveDrafts = false } = options
    clearRemotePracticeState()
    if (!preserveDrafts) {
      clearSubjectiveDrafts()
    }
  }

  function applySubmissionRecord(item) {
    const key = getQuestionKey(item)
    if (!key) return

    submittedMap[key] = true

    const selectedOption = String(item?.selectedOption || '').trim()
    if (selectedOption) {
      choiceAnswers[key] = selectedOption
    } else if (choiceAnswers[key]) {
      delete choiceAnswers[key]
    }

    const subjectiveAnswer = String(item?.subjectiveAnswer || '')
    const questionType = String(item?.questionType || '').trim()
    questionStatus[key] = resolveSubmissionStatus({
      questionType,
      isCorrect: typeof item?.isCorrect === 'boolean' ? item.isCorrect : null,
      selectedOption,
      subjectiveAnswer
    })

    if (questionType === 'subjective' || subjectiveAnswer.length > 0) {
      subjectiveAnswerMap[key] = subjectiveAnswer
    } else if (subjectiveAnswerMap[key]) {
      delete subjectiveAnswerMap[key]
    }

    submissionMetaMap[key] = {
      questionType: questionType || submissionMetaMap[key]?.questionType || '',
      attemptCount: Math.max(Number(item?.attemptCount || 0), 1),
      submittedAt: Number(item?.submittedAt || 0)
    }
  }

  async function syncQuestionStatusFromServer() {
    try {
      const submissionItems = await fetchAnswerSubmissions()
      clearRemotePracticeState()
      submissionItems.forEach((item) => {
        applySubmissionRecord(item)
      })
    } catch {
      clearRemotePracticeState()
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

  function subjectiveDraftFor(input) {
    return subjectiveDraftMap[questionKey(input)] || ''
  }

  function subjectiveAnswerFor(input) {
    return subjectiveAnswerMap[questionKey(input)] || ''
  }

  function submissionMetaFor(input) {
    return submissionMetaMap[questionKey(input)] || null
  }

  function setChoiceFor(input, optionKey) {
    choiceAnswers[questionKey(input)] = optionKey
  }

  function setSubjectiveDraftFor(input, draftText) {
    const key = questionKey(input)
    if (!key) return

    const nextText = String(draftText || '').slice(0, 5000)
    if (nextText.length > 0) {
      subjectiveDraftMap[key] = nextText
    } else if (subjectiveDraftMap[key]) {
      delete subjectiveDraftMap[key]
    }

    persistSubjectiveDrafts()
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    if (!question) return false

    const key = questionKey(question)
    if (!key) return false
    const subjectiveAnswer = question.type === 'subjective' ? String(options?.subjectiveAnswer ?? subjectiveDraftMap[key] ?? '').trim() : ''

    if (question.type === 'choice' && !choiceAnswers[key]) {
      return false
    }
    if (question.type === 'subjective' && !subjectiveAnswer) {
      return false
    }

    if (question.type === 'choice' && choiceAnswers[key] !== question.answer) {
      onMarkWrong?.(question)
    }

    questionStatus[key] = resolveSubmissionStatus({
      questionType: question.type,
      isCorrect: question.type === 'choice' ? choiceAnswers[key] === question.answer : null,
      selectedOption: question.type === 'choice' ? choiceAnswers[key] || '' : '',
      subjectiveAnswer
    })

    submittedMap[key] = true
    analysisVisibleMap[key] = true
    submissionMetaMap[key] = {
      questionType: question.type,
      attemptCount: Math.max(Number(submissionMetaMap[key]?.attemptCount || 0) + 1, 1),
      submittedAt: Date.now()
    }

    if (question.type === 'subjective') {
      subjectiveAnswerMap[key] = subjectiveAnswer
      if (subjectiveDraftMap[key]) {
        delete subjectiveDraftMap[key]
        persistSubjectiveDrafts()
      }
    }

    if (isLoggedInRef?.value) {
      submitAnswerRecord({
        year: Number(question.year || selectedYearRef.value),
        questionId: question.id,
        questionUid: question.questionUid || '',
        selectedOption: question.type === 'choice' ? choiceAnswers[key] || '' : '',
        subjectiveAnswer
      })
        .then((item) => {
          applySubmissionRecord(item)
        })
        .catch(() => {})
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
    submissionMetaMap,
    questionKey,
    selectedOptionFor,
    submittedFor,
    analysisVisibleFor,
    subjectiveDraftFor,
    subjectiveAnswerFor,
    submissionMetaFor,
    setChoiceFor,
    setSubjectiveDraftFor,
    submitForQuestion,
    toggleAnalysisFor,
    syncQuestionStatusFromServer,
    resetQuestionStatus
  }
}
