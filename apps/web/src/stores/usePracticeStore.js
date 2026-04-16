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
import { readPracticeDraftBuckets, writePracticeDrafts } from '../adapters/practiceDraftStorage'
import { getQuestionKey } from '../utils/questionIdentity'

// 学习端作答状态的单一真相源。这里同时维护本地草稿、已提交结果、
// 解析展开状态以及服务端回放后的提交元数据，避免不同工作区各管一份。

let practiceStore

function normalizeExamCode(examCode = '') {
  return String(examCode || '').trim()
}

function createPracticeStore() {
  const questionStatus = reactive({})
  const choiceAnswers = reactive({})
  const submittedMap = reactive({})
  const analysisVisibleMap = reactive({})
  const subjectiveDraftMap = reactive(readPracticeDraftBuckets())
  const subjectiveAnswerMap = reactive({})
  const submissionMetaMap = reactive({})
  const submissionSyncStateByKey = reactive({})
  const submissionSyncErrorByKey = reactive({})
  const pendingSubmissionByKey = reactive({})

  function clearReactiveMap(target) {
    Object.keys(target).forEach((key) => {
      delete target[key]
    })
  }

  function ensureDraftBucket(examCode = '') {
    const normalizedExamCode = normalizeExamCode(examCode)
    if (!normalizedExamCode) return null
    if (!subjectiveDraftMap[normalizedExamCode] || typeof subjectiveDraftMap[normalizedExamCode] !== 'object') {
      subjectiveDraftMap[normalizedExamCode] = {}
    }
    return subjectiveDraftMap[normalizedExamCode]
  }

  function persistSubjectiveDrafts(examCode = '') {
    const normalizedExamCode = normalizeExamCode(examCode)
    if (!normalizedExamCode) return
    writePracticeDrafts(normalizedExamCode, ensureDraftBucket(normalizedExamCode) || {})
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
    clearReactiveMap(submissionSyncStateByKey)
    clearReactiveMap(submissionSyncErrorByKey)
    clearReactiveMap(pendingSubmissionByKey)
  }

  function clearSubjectiveDrafts(examCode = '') {
    const normalizedExamCode = String(examCode || '').trim()
    if (!normalizedExamCode) {
      Object.keys(subjectiveDraftMap).forEach((bucketKey) => {
        clearReactiveMap(subjectiveDraftMap[bucketKey] || {})
        delete subjectiveDraftMap[bucketKey]
        writePracticeDrafts(bucketKey, {})
      })
      return
    }

    clearReactiveMap(ensureDraftBucket(normalizedExamCode))
    persistSubjectiveDrafts(normalizedExamCode)
  }

  function reset(options = {}) {
    const { preserveDrafts = false, examCode = '' } = options
    clearRemotePracticeState()

    if (!preserveDrafts) {
      clearSubjectiveDrafts(examCode)
    }
  }

  function resolveKey(input) {
    return getQuestionKey(input)
  }

  function resolveDraftEntryKey(input, examCode = '') {
    const key = resolveKey(input)
    const normalizedExamCode = normalizeExamCode(examCode)
    if (!key || !normalizedExamCode) return ''
    return `${normalizedExamCode}:${key}`
  }

  function applySubmissionRecord(item) {
    // 把接口返回的提交记录统一收敛成前端按题缓存结构，
    // 让题板、抽屉和统计读取的都是同一套派生状态。
    const key = resolveKey(item)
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
    submissionSyncStateByKey[key] = 'synced'
    submissionSyncErrorByKey[key] = ''
    delete pendingSubmissionByKey[key]
  }

  async function syncFromServer(options = {}) {
    const { examCode = '', year } = options
    try {
      // 同步时只重建“已提交/已判定”的远端状态，本地草稿继续保留，
      // 这样用户正在写的主观题不会被登录回放覆盖。
      const submissionItems = await fetchAnswerSubmissions(
        year ? { examCode, year } : { examCode }
      )
      clearRemotePracticeState()
      submissionItems.forEach((item) => {
        applySubmissionRecord(item)
      })
    } catch {
      clearRemotePracticeState()
    }
  }

  function selectedOptionFor(input) {
    return choiceAnswers[resolveKey(input)] || ''
  }

  function submittedFor(input) {
    return Boolean(submittedMap[resolveKey(input)])
  }

  function analysisVisibleFor(input) {
    return Boolean(analysisVisibleMap[resolveKey(input)])
  }

  function subjectiveDraftFor(input, examCode = '') {
    const draftBucket = ensureDraftBucket(examCode)
    const key = resolveDraftEntryKey(input, examCode)
    if (!draftBucket || !key) return ''
    return draftBucket[key] || ''
  }

  function subjectiveAnswerFor(input) {
    return subjectiveAnswerMap[resolveKey(input)] || ''
  }

  function submissionMetaFor(input) {
    return submissionMetaMap[resolveKey(input)] || null
  }

  function submissionSyncStateFor(input) {
    return submissionSyncStateByKey[resolveKey(input)] || 'idle'
  }

  function submissionSyncErrorFor(input) {
    return submissionSyncErrorByKey[resolveKey(input)] || ''
  }

  function setChoiceFor(input, optionKey) {
    const key = resolveKey(input)
    if (!key) return
    choiceAnswers[key] = String(optionKey || '').trim().toUpperCase()
  }

  function setSubjectiveDraftFor(input, draftText, examCode = '') {
    const key = resolveDraftEntryKey(input, examCode)
    if (!key) return
    const draftBucket = ensureDraftBucket(examCode)
    if (!draftBucket) return

    const nextText = String(draftText || '').slice(0, 5000)
    if (nextText.length > 0) {
      draftBucket[key] = nextText
    } else {
      delete draftBucket[key]
    }

    persistSubjectiveDrafts(examCode)
  }

  function toggleAnalysisFor(input) {
    const key = resolveKey(input)
    if (!key) return
    analysisVisibleMap[key] = !analysisVisibleMap[key]
  }

  function persistSubmission(key) {
    const payload = pendingSubmissionByKey[key]
    if (!payload) return Promise.resolve(false)

    submissionSyncStateByKey[key] = 'syncing'
    submissionSyncErrorByKey[key] = ''

    return submitAnswerRecord(payload)
      .then((item) => {
        applySubmissionRecord(item)
        submissionSyncStateByKey[key] = 'synced'
        submissionSyncErrorByKey[key] = ''
        delete pendingSubmissionByKey[key]
        return true
      })
      .catch((error) => {
        submissionSyncStateByKey[key] = 'failed'
        submissionSyncErrorByKey[key] = error?.message || '答案同步失败，请稍后重试'
        return false
      })
  }

  function retrySubmissionForQuestion(question) {
    const key = resolveKey(question)
    if (!key || !pendingSubmissionByKey[key]) return Promise.resolve(false)
    return persistSubmission(key)
  }

  function submitForQuestion(question, onMarkWrong, options = {}) {
    if (!question) return false

    const key = resolveKey(question)
    if (!key) return false

    const examCode = String(options?.examCode || '').trim()
    const draftEntryKey = resolveDraftEntryKey(question, examCode)
    const draftText = String(options?.subjectiveAnswer ?? ensureDraftBucket(examCode)?.[draftEntryKey] ?? '').trim()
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
      const draftBucket = ensureDraftBucket(examCode)
      if (draftBucket && draftEntryKey) {
        delete draftBucket[draftEntryKey]
        persistSubjectiveDrafts(examCode)
      }
    }

    if (options?.isLoggedIn) {
      // 学习端提交接口走后台异步回放；这里不阻塞当前交互，
      // 成功后再用服务端记录覆盖本地元数据，失败时保留 payload 供用户重试。
      pendingSubmissionByKey[key] = {
        ...(examCode ? { examCode } : {}),
        questionUid: question.questionUid || '',
        selectedOption: submission.selectedOption,
        subjectiveAnswer: submission.subjectiveAnswer
      }
      persistSubmission(key)
    } else {
      submissionSyncStateByKey[key] = 'idle'
      submissionSyncErrorByKey[key] = ''
      delete pendingSubmissionByKey[key]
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
    submissionSyncStateByKey,
    submissionSyncErrorByKey,
    selectedOptionFor,
    submittedFor,
    analysisVisibleFor,
    subjectiveDraftFor,
    subjectiveAnswerFor,
    submissionMetaFor,
    submissionSyncStateFor,
    submissionSyncErrorFor,
    setChoiceFor,
    setSubjectiveDraftFor,
    submitForQuestion,
    retrySubmissionForQuestion,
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
