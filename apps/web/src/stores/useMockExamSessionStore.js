import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { isQuestionAnswered } from '../question-types/registry'
import { fetchExamSessionDetail, saveExamAnswer, submitExamSession, uploadExamSubjectiveAnswerImage } from '../repositories/examRepository'

// 维护整卷进行中会话的完整状态。这里把本地乐观更新、按题自动保存、
// 以及服务端时间偏移集中在一起，路由层恢复会话时就不用重复推导规则。

function createEmptyAnswer() {
  return {
    questionUid: '',
    selectedOption: '',
    subjectiveAnswer: '',
    subjectiveAnswerMode: 'text',
    subjectiveAnswerAttachment: null,
    subjectiveOcrText: '',
    subjectiveOcrStatus: 'not_applicable',
    subjectiveOcrWarnings: [],
    subjectiveOcrError: '',
    subjectiveOcrProcessedAt: '',
    isMarked: false,
    savedAt: '',
    isCorrect: null,
    scoreAwarded: 0
  }
}

function createEmptyImageState() {
  return {
    uploading: false,
    errorText: ''
  }
}

function hasAnswered(answer, question) {
  if (!answer || !question) return false
  return isQuestionAnswered(question, answer)
}

export function useMockExamSessionStore(sessionIdRef) {
  const loading = ref(false)
  const errorText = ref('')
  const saveErrorText = ref('')
  const submitting = ref(false)
  const session = ref(null)
  const items = ref([])
  const answersByUid = ref({})
  const currentIndex = ref(0)
  const saveStateByUid = ref({})
  const answerRevisionByUid = ref({})
  const lastSyncedAt = ref('')
  const serverOffsetMs = ref(0)
  const nowMs = ref(Date.now())
  const timedOutSubmissionTriggered = ref(false)
  const imageStateByUid = ref({})

  const saveTimers = new Map()
  let clockTimer = 0

  const currentQuestion = computed(() => items.value[currentIndex.value] || null)
  const currentQuestionUid = computed(() => currentQuestion.value?.questionUid || '')
  // 始终返回结构完整的答题对象，这样面板在服务端尚未创建该题答案记录时
  // 也能稳定绑定，不需要到处判空。
  const currentAnswer = computed(() => {
    const questionUid = currentQuestionUid.value
    if (!questionUid) return createEmptyAnswer()
    return {
      ...createEmptyAnswer(),
      questionUid,
      ...(answersByUid.value[questionUid] || {})
    }
  })
  const answeredCount = computed(() => {
    return items.value.filter((item) => hasAnswered(answersByUid.value[item.questionUid], item)).length
  })
  const markedCount = computed(() => {
    return items.value.filter((item) => Boolean(answersByUid.value[item.questionUid]?.isMarked)).length
  })
  const remainingCount = computed(() => Math.max(items.value.length - answeredCount.value, 0))
  // 倒计时以服务端时间为准，而不是浏览器本地时间，避免刷新页面或跨设备
  // 继续作答时和后端过期时间出现偏差。
  const remainingSeconds = computed(() => {
    const expiresAt = Date.parse(session.value?.expiresAt || '')
    if (!expiresAt) return 0
    const estimatedNow = nowMs.value + serverOffsetMs.value
    return Math.max(Math.ceil((expiresAt - estimatedNow) / 1000), 0)
  })
  const currentSaveState = computed(() => saveStateByUid.value[currentQuestionUid.value] || 'idle')
  const currentSubjectiveImageState = computed(() => ({
    ...createEmptyImageState(),
    ...(imageStateByUid.value[currentQuestionUid.value] || {})
  }))
  const currentSaveMessage = computed(() => {
    if (saveErrorText.value) return saveErrorText.value
    if (currentSaveState.value === 'saving') return '正在自动保存...'
    if (currentSaveState.value === 'saved') {
      const savedAt = answersByUid.value[currentQuestionUid.value]?.savedAt || lastSyncedAt.value
      if (!savedAt) return '已自动保存'
      const timestamp = Date.parse(savedAt)
      if (!Number.isFinite(timestamp)) return '已自动保存'
      try {
        const formatter = new Intl.DateTimeFormat('zh-CN', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit'
        })
        return `已自动保存 ${formatter.format(timestamp)}`
      } catch {
        return '已自动保存'
      }
    }
    return '作答会自动保存'
  })

  function setClockActive(active) {
    window.clearInterval(clockTimer)
    clockTimer = 0
    if (!active) return
    clockTimer = window.setInterval(() => {
      nowMs.value = Date.now()
    }, 1000)
  }

  function replaceAnswers(answers) {
    const nextAnswers = {}
    const nextRevisions = {}
    answers.forEach((answer) => {
      if (!answer?.questionUid) return
      nextAnswers[answer.questionUid] = {
        ...createEmptyAnswer(),
        ...answer
      }
      nextRevisions[answer.questionUid] = answerRevisionByUid.value[answer.questionUid] || 0
    })
    answersByUid.value = nextAnswers
    answerRevisionByUid.value = nextRevisions
  }

  async function loadSession(sessionId) {
    if (!sessionId) {
      session.value = null
      items.value = []
      answersByUid.value = {}
      answerRevisionByUid.value = {}
      currentIndex.value = 0
      errorText.value = ''
      saveErrorText.value = ''
      imageStateByUid.value = {}
      setClockActive(false)
      return
    }

    loading.value = true
    errorText.value = ''
    saveErrorText.value = ''

    try {
      // 重新加载时一次性恢复整场考试快照，并尽量停留在用户刚才所在的题目，
      // 这样断线重连或重试后不会打断当前作答位置。
      const payload = await fetchExamSessionDetail(sessionId)
      session.value = payload.session
      items.value = payload.items
      replaceAnswers(payload.answers)
      imageStateByUid.value = {}
      lastSyncedAt.value = payload.serverNow || ''
      serverOffsetMs.value = payload.serverNow ? Date.parse(payload.serverNow) - Date.now() : 0
      timedOutSubmissionTriggered.value = false

      const activeQuestionUid = currentQuestion.value?.questionUid || ''
      if (activeQuestionUid) {
        const matchedIndex = payload.items.findIndex((item) => item.questionUid === activeQuestionUid)
        currentIndex.value = matchedIndex >= 0 ? matchedIndex : 0
      } else {
        currentIndex.value = 0
      }

      setClockActive(payload.session?.status === 'in_progress')
    } catch (error) {
      errorText.value = error?.message || '加载考试失败，请稍后重试'
      session.value = null
      items.value = []
      answersByUid.value = {}
      answerRevisionByUid.value = {}
      imageStateByUid.value = {}
      setClockActive(false)
    } finally {
      loading.value = false
    }
  }

  function selectQuestion(questionUid) {
    const nextIndex = items.value.findIndex((item) => item.questionUid === questionUid)
    if (nextIndex >= 0) {
      currentIndex.value = nextIndex
    }
  }

  function goPrev() {
    currentIndex.value = Math.max(currentIndex.value - 1, 0)
  }

  function goNext() {
    currentIndex.value = Math.min(currentIndex.value + 1, Math.max(items.value.length - 1, 0))
  }

  function updateLocalAnswer(questionUid, patch) {
    const nextRevision = (answerRevisionByUid.value[questionUid] || 0) + 1
    answersByUid.value = {
      ...answersByUid.value,
      [questionUid]: {
        ...createEmptyAnswer(),
        questionUid,
        ...(answersByUid.value[questionUid] || {}),
        ...patch
      }
    }
    answerRevisionByUid.value = {
      ...answerRevisionByUid.value,
      [questionUid]: nextRevision
    }
  }

  function updateImageState(questionUid, patch) {
    imageStateByUid.value = {
      ...imageStateByUid.value,
      [questionUid]: {
        ...createEmptyImageState(),
        ...(imageStateByUid.value[questionUid] || {}),
        ...patch
      }
    }
  }

  async function persistAnswer(questionUid) {
    if (!session.value?.id || session.value.status !== 'in_progress') return
    const answer = answersByUid.value[questionUid]
    if (!answer) return
    const localRevision = answerRevisionByUid.value[questionUid] || 0
    const answerSnapshot = {
      selectedOption: answer.selectedOption || '',
      subjectiveAnswer: answer.subjectiveAnswer || '',
      subjectiveAnswerMode: answer.subjectiveAnswerMode || 'text',
      isMarked: Boolean(answer.isMarked)
    }

    // 按题粒度保存，避免高频输入把整场考试都串成一个待完成请求，
    // 也让当前题和其他题的保存互不影响。
    saveStateByUid.value = {
      ...saveStateByUid.value,
      [questionUid]: 'saving'
    }
    saveErrorText.value = ''

    try {
      const response = await saveExamAnswer(session.value.id, questionUid, answerSnapshot)
      const latestRevision = answerRevisionByUid.value[questionUid] || 0
      if (latestRevision !== localRevision) {
        return
      }
      lastSyncedAt.value = response.savedAt || lastSyncedAt.value
      updateLocalAnswer(questionUid, response.answer)
      saveStateByUid.value = {
        ...saveStateByUid.value,
        [questionUid]: 'saved'
      }
    } catch (error) {
      const latestRevision = answerRevisionByUid.value[questionUid] || 0
      if (latestRevision !== localRevision) {
        return
      }
      saveErrorText.value = error?.message || '自动保存失败，请稍后重试'
      saveStateByUid.value = {
        ...saveStateByUid.value,
        [questionUid]: 'error'
      }
    }
  }

  function scheduleSave(questionUid, delay = 320) {
    // 每道题各自做防抖，这样选择、标记、输入文本都只保留最后一次意图，
    // 同时不阻塞其他题目的独立保存。
    window.clearTimeout(saveTimers.get(questionUid) || 0)
    const timerId = window.setTimeout(async () => {
      saveTimers.delete(questionUid)
      await persistAnswer(questionUid)
    }, delay)
    saveTimers.set(questionUid, timerId)
  }

  function selectChoice(questionUid, optionKey) {
    updateLocalAnswer(questionUid, {
      selectedOption: String(optionKey || '').trim().toUpperCase()
    })
    scheduleSave(questionUid, 200)
  }

  function updateSubjectiveAnswer(questionUid, text) {
    updateLocalAnswer(questionUid, {
      subjectiveAnswerMode: 'text',
      subjectiveAnswer: String(text || '').slice(0, 5000),
      subjectiveAnswerAttachment: null,
      subjectiveOcrText: '',
      subjectiveOcrStatus: 'not_applicable',
      subjectiveOcrWarnings: [],
      subjectiveOcrError: '',
      subjectiveOcrProcessedAt: ''
    })
    scheduleSave(questionUid, 450)
  }

  function updateSubjectiveAnswerMode(questionUid, mode) {
    const normalizedMode = String(mode || 'text') === 'image' ? 'image' : 'text'
    updateLocalAnswer(questionUid, {
      subjectiveAnswerMode: normalizedMode,
      subjectiveAnswer: normalizedMode === 'image' ? '' : answersByUid.value[questionUid]?.subjectiveAnswer || '',
      subjectiveAnswerAttachment: normalizedMode === 'text' ? null : answersByUid.value[questionUid]?.subjectiveAnswerAttachment || null,
      subjectiveOcrText: '',
      subjectiveOcrStatus: normalizedMode === 'image' && answersByUid.value[questionUid]?.subjectiveAnswerAttachment?.url
        ? 'pending'
        : 'not_applicable',
      subjectiveOcrWarnings: [],
      subjectiveOcrError: '',
      subjectiveOcrProcessedAt: ''
    })
    scheduleSave(questionUid, 180)
  }

  async function uploadSubjectiveAnswerImage(questionUid, file) {
    if (!session.value?.id || session.value.status !== 'in_progress' || !questionUid || !file) return null

    updateImageState(questionUid, {
      uploading: true,
      errorText: ''
    })

    try {
      const response = await uploadExamSubjectiveAnswerImage(session.value.id, questionUid, file)
      updateLocalAnswer(questionUid, response.answer?.questionUid
        ? response.answer
        : {
            subjectiveAnswerMode: 'image',
            subjectiveAnswer: '',
            subjectiveAnswerAttachment: response.attachment || null,
            subjectiveOcrStatus: response.attachment?.url ? 'pending' : 'not_applicable',
            subjectiveOcrText: '',
            subjectiveOcrWarnings: [],
            subjectiveOcrError: '',
            subjectiveOcrProcessedAt: '',
            savedAt: response.savedAt || answersByUid.value[questionUid]?.savedAt || ''
          })
      updateImageState(questionUid, {
        uploading: false,
        errorText: ''
      })
      return response
    } catch (error) {
      updateImageState(questionUid, {
        uploading: false,
        errorText: error?.message || '作答图片上传失败，请稍后重试'
      })
      return null
    }
  }

  function toggleMark(questionUid) {
    const current = Boolean(answersByUid.value[questionUid]?.isMarked)
    updateLocalAnswer(questionUid, {
      isMarked: !current
    })
    scheduleSave(questionUid, 120)
  }

  async function flushPendingSaves() {
    // 交卷前先清空所有防抖中的保存任务，确保后端判分时看到的状态
    // 就是用户当前界面上的最终答案。
    const pendingQuestionUids = Array.from(saveTimers.keys())
    pendingQuestionUids.forEach((questionUid) => {
      window.clearTimeout(saveTimers.get(questionUid) || 0)
      saveTimers.delete(questionUid)
    })
    for (const questionUid of pendingQuestionUids) {
      await persistAnswer(questionUid)
    }
  }

  async function submit() {
    if (!session.value?.id || session.value.status !== 'in_progress' || submitting.value) return null

    submitting.value = true
    saveErrorText.value = ''
    try {
      await flushPendingSaves()
      const response = await submitExamSession(session.value.id)
      session.value = {
        ...session.value,
        status: response?.status || 'submitted'
      }
      setClockActive(false)
      return response
    } catch (error) {
      saveErrorText.value = error?.message || '交卷失败，请稍后重试'
      return null
    } finally {
      submitting.value = false
    }
  }

  function markTimedOutSubmissionTriggered() {
    timedOutSubmissionTriggered.value = true
  }

  function clearTimedOutSubmissionTriggered() {
    timedOutSubmissionTriggered.value = false
  }

  watch(
    sessionIdRef,
    (sessionId) => {
      loadSession(Number(sessionId || 0))
    },
    { immediate: true }
  )

  onBeforeUnmount(() => {
    setClockActive(false)
    saveTimers.forEach((timerId) => {
      window.clearTimeout(timerId)
    })
    saveTimers.clear()
  })

  return {
    loading,
    errorText,
    saveErrorText,
    submitting,
    session,
    items,
    answersByUid,
    currentIndex,
    currentQuestion,
    currentQuestionUid,
    currentAnswer,
    answeredCount,
    markedCount,
    remainingCount,
    remainingSeconds,
    currentSaveState,
    currentSubjectiveImageState,
    currentSaveMessage,
    timedOutSubmissionTriggered,
    loadSession,
    selectQuestion,
    goPrev,
    goNext,
    selectChoice,
    updateSubjectiveAnswerMode,
    updateSubjectiveAnswer,
    uploadSubjectiveAnswerImage,
    toggleMark,
    flushPendingSaves,
    submit,
    markTimedOutSubmissionTriggered,
    clearTimedOutSubmissionTriggered
  }
}
