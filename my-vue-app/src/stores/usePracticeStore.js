import { reactive } from 'vue'
import { fetchAnswerSubmissions, submitAnswerRecord } from '../repositories/answerRepository'
import {
  buildPracticeSubmission,
  inferQuestionType,
  questionUsesTextSubmission,
  resolveQuestionAnswerStatus,
  shouldAutoCollectWrong,
  validatePracticeSubmission
} from '../question-types/registry'
import { readPracticeDrafts, writePracticeDrafts } from '../adapters/practiceDraftStorage'
import { getQuestionKey } from '../utils/questionIdentity'

// 学习端作答状态的单一真相源。这里同时维护本地草稿、已提交结果、
// 解析展开状态以及服务端回放后的提交元数据，避免不同工作区各管一份。

let practiceStore

function createPracticeStore() {
  const questionStatus = reactive({})
  const choiceAnswers = reactive({})
  const submittedMap = reactive({})
  const analysisVisibleMap = reactive({})
  const subjectiveDraftMap = reactive(readPracticeDrafts())
  const subjectiveAnswerMap = reactive({})
  const submissionMetaMap = reactive({})

  function clearReactiveMap(target) {
    Object.keys(target).forEach((key) => {
      delete target[key]
    })
  }

  function persistSubjectiveDrafts() {
    writePracticeDrafts(subjectiveDraftMap)
  }

  function clearRemotePracticeState() {
    // 这里只清理由服务端或提交结果派生出的状态，不动本地草稿，
    // 这样登录切换或重新同步时不会误伤仍在编辑中的主观题内容。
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

  function reset(options = {}) {
    const { preserveDrafts = false } = options
    clearRemotePracticeState()

    if (!preserveDrafts) {
      clearSubjectiveDrafts()
    }
  }

  function resolveKey(input, fallbackYear = null) {
    return getQuestionKey(input, fallbackYear)
  }

  function applySubmissionRecord(item, fallbackYear = null) {
    // 把接口返回的提交记录统一收敛成前端按题缓存结构，
    // 让题板、抽屉和统计读取的都是同一套派生状态。
    const key = resolveKey(item, fallbackYear)
    if (!key) return

    const selectedOption = String(item?.selectedOption || '').trim().toUpperCase()
    const subjectiveAnswer = String(item?.subjectiveAnswer || '')
    const normalizedType = inferQuestionType(item)
    const usesTextSubmission = questionUsesTextSubmission(normalizedType)

    submittedMap[key] = true

    if (selectedOption) {
      choiceAnswers[key] = selectedOption
    } else {
      delete choiceAnswers[key]
    }

    if (subjectiveAnswer.length > 0 || usesTextSubmission) {
      subjectiveAnswerMap[key] = subjectiveAnswer
    } else {
      delete subjectiveAnswerMap[key]
    }

    questionStatus[key] = resolveQuestionAnswerStatus(
      {
        ...item,
        type: normalizedType
      },
      {
        selectedOption,
        subjectiveAnswer,
        isCorrect: typeof item?.isCorrect === 'boolean' ? item.isCorrect : null
      }
    )

    submissionMetaMap[key] = {
      questionType: normalizedType,
      attemptCount: Math.max(Number(item?.attemptCount || 0), 1),
      submittedAt: Number(item?.submittedAt || 0)
    }
  }

  async function syncFromServer(options = {}) {
    const { year } = options
    try {
      // 同步时只重建“已提交/已判定”的远端状态，本地草稿继续保留，
      // 这样用户正在写的主观题不会被登录回放覆盖。
      const submissionItems = await fetchAnswerSubmissions(year ? { year } : {})
      clearRemotePracticeState()
      submissionItems.forEach((item) => {
        applySubmissionRecord(item, year || null)
      })
    } catch {
      clearRemotePracticeState()
    }
  }

  function selectedOptionFor(input, fallbackYear = null) {
    return choiceAnswers[resolveKey(input, fallbackYear)] || ''
  }

  function submittedFor(input, fallbackYear = null) {
    return Boolean(submittedMap[resolveKey(input, fallbackYear)])
  }

  function analysisVisibleFor(input, fallbackYear = null) {
    return Boolean(analysisVisibleMap[resolveKey(input, fallbackYear)])
  }

  function subjectiveDraftFor(input, fallbackYear = null) {
    return subjectiveDraftMap[resolveKey(input, fallbackYear)] || ''
  }

  function subjectiveAnswerFor(input, fallbackYear = null) {
    return subjectiveAnswerMap[resolveKey(input, fallbackYear)] || ''
  }

  function submissionMetaFor(input, fallbackYear = null) {
    return submissionMetaMap[resolveKey(input, fallbackYear)] || null
  }

  function setChoiceFor(input, optionKey, fallbackYear = null) {
    const key = resolveKey(input, fallbackYear)
    if (!key) return
    choiceAnswers[key] = String(optionKey || '').trim().toUpperCase()
  }

  function setSubjectiveDraftFor(input, draftText, fallbackYear = null) {
    const key = resolveKey(input, fallbackYear)
    if (!key) return

    const nextText = String(draftText || '').slice(0, 5000)
    if (nextText.length > 0) {
      subjectiveDraftMap[key] = nextText
    } else {
      delete subjectiveDraftMap[key]
    }

    persistSubjectiveDrafts()
  }

  function toggleAnalysisFor(input, fallbackYear = null) {
    const key = resolveKey(input, fallbackYear)
    if (!key) return
    analysisVisibleMap[key] = !analysisVisibleMap[key]
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    if (!question) return false

    const fallbackYear = Number(options?.fallbackYear || question?.year || 0) || null
    const key = resolveKey(question, fallbackYear)
    if (!key) return false

    const draftText = String(options?.subjectiveAnswer ?? subjectiveDraftMap[key] ?? '').trim()
    const submission = buildPracticeSubmission(question, {
      selectedOption: choiceAnswers[key] || '',
      subjectiveAnswer: draftText
    })
    const usesTextSubmission = questionUsesTextSubmission(question?.type)

    if (!validatePracticeSubmission(question, submission)) {
      return false
    }

    if (shouldAutoCollectWrong(question, submission)) {
      onMarkWrong?.(question)
    }

    // 先在本地立即更新结果态和解析展开，保证提交流程的即时反馈；
    // 若用户已登录，再把同一份结果异步回写到服务端。
    questionStatus[key] = resolveQuestionAnswerStatus(question, {
      ...submission,
      isCorrect: submission.isCorrect
    })
    submittedMap[key] = true
    analysisVisibleMap[key] = true
    submissionMetaMap[key] = {
      questionType: inferQuestionType(question),
      attemptCount: Math.max(Number(submissionMetaMap[key]?.attemptCount || 0) + 1, 1),
      submittedAt: Date.now()
    }

    if (usesTextSubmission) {
      // 主观题提交后，草稿职责结束，后续展示改为“已提交答案”视角。
      subjectiveAnswerMap[key] = submission.subjectiveAnswer
      delete subjectiveDraftMap[key]
      persistSubjectiveDrafts()
    }

    if (options?.isLoggedIn) {
      // 学习端提交接口走后台异步回放；这里不阻塞当前交互，
      // 成功后再用服务端记录覆盖本地元数据，失败则等待下次同步修正。
      submitAnswerRecord({
        year: Number(question.year || fallbackYear),
        questionId: question.id,
        questionUid: question.questionUid || '',
        selectedOption: submission.selectedOption,
        subjectiveAnswer: submission.subjectiveAnswer
      })
        .then((item) => {
          applySubmissionRecord(item, fallbackYear)
        })
        .catch(() => {})
    }

    return true
  }

  return {
    questionStatus,
    choiceAnswers,
    submittedMap,
    analysisVisibleMap,
    subjectiveDraftMap,
    subjectiveAnswerMap,
    submissionMetaMap,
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
    syncFromServer,
    reset,
    applySubmissionRecord
  }
}

export function usePracticeStore() {
  if (!practiceStore) {
    practiceStore = createPracticeStore()
  }

  return practiceStore
}
