import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { fetchExamSessionDetail, saveExamAnswer, submitExamSession } from '../services/examApi'

function createEmptyAnswer() {
  return {
    questionUid: '',
    selectedOption: '',
    subjectiveAnswer: '',
    isMarked: false,
    savedAt: '',
    isCorrect: null,
    scoreAwarded: 0
  }
}

function hasAnswered(answer, question) {
  if (!answer || !question) return false
  if (question.type === 'subjective') {
    return Boolean(String(answer.subjectiveAnswer || '').trim())
  }
  return Boolean(String(answer.selectedOption || '').trim())
}

export function useMockExamSession(sessionIdRef) {
  const loading = ref(false)
  const errorText = ref('')
  const saveErrorText = ref('')
  const submitting = ref(false)
  const session = ref(null)
  const items = ref([])
  const answersByUid = ref({})
  const currentIndex = ref(0)
  const saveStateByUid = ref({})
  const lastSyncedAt = ref('')
  const serverOffsetMs = ref(0)
  const nowMs = ref(Date.now())
  const timedOutSubmissionTriggered = ref(false)

  const saveTimers = new Map()
  let clockTimer = 0

  const currentQuestion = computed(() => items.value[currentIndex.value] || null)
  const currentQuestionUid = computed(() => currentQuestion.value?.questionUid || '')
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
  const remainingSeconds = computed(() => {
    const expiresAt = Date.parse(session.value?.expiresAt || '')
    if (!expiresAt) return 0
    const estimatedNow = nowMs.value + serverOffsetMs.value
    return Math.max(Math.ceil((expiresAt - estimatedNow) / 1000), 0)
  })
  const currentSaveState = computed(() => saveStateByUid.value[currentQuestionUid.value] || 'idle')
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
    answers.forEach((answer) => {
      if (!answer?.questionUid) return
      nextAnswers[answer.questionUid] = {
        ...createEmptyAnswer(),
        ...answer
      }
    })
    answersByUid.value = nextAnswers
  }

  async function loadSession(sessionId) {
    if (!sessionId) {
      session.value = null
      items.value = []
      answersByUid.value = {}
      currentIndex.value = 0
      errorText.value = ''
      saveErrorText.value = ''
      setClockActive(false)
      return
    }

    loading.value = true
    errorText.value = ''
    saveErrorText.value = ''

    try {
      const payload = await fetchExamSessionDetail(sessionId)
      session.value = payload.session
      items.value = payload.items
      replaceAnswers(payload.answers)
      lastSyncedAt.value = payload.serverNow || ''
      serverOffsetMs.value = payload.serverNow ? Date.parse(payload.serverNow) - Date.now() : 0
      timedOutSubmissionTriggered.value = false

      const currentQuestionUid = currentQuestion.value?.questionUid || ''
      if (currentQuestionUid) {
        const matchedIndex = payload.items.findIndex((item) => item.questionUid === currentQuestionUid)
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
    answersByUid.value = {
      ...answersByUid.value,
      [questionUid]: {
        ...createEmptyAnswer(),
        questionUid,
        ...(answersByUid.value[questionUid] || {}),
        ...patch
      }
    }
  }

  async function persistAnswer(questionUid) {
    if (!session.value?.id || session.value.status !== 'in_progress') return
    const answer = answersByUid.value[questionUid]
    if (!answer) return

    saveStateByUid.value = {
      ...saveStateByUid.value,
      [questionUid]: 'saving'
    }
    saveErrorText.value = ''

    try {
      const response = await saveExamAnswer(session.value.id, questionUid, answer)
      lastSyncedAt.value = response.savedAt || lastSyncedAt.value
      updateLocalAnswer(questionUid, response.answer)
      saveStateByUid.value = {
        ...saveStateByUid.value,
        [questionUid]: 'saved'
      }
    } catch (error) {
      saveErrorText.value = error?.message || '自动保存失败，请稍后重试'
      saveStateByUid.value = {
        ...saveStateByUid.value,
        [questionUid]: 'error'
      }
    }
  }

  function scheduleSave(questionUid, delay = 320) {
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
      subjectiveAnswer: String(text || '').slice(0, 5000)
    })
    scheduleSave(questionUid, 450)
  }

  function toggleMark(questionUid) {
    const current = Boolean(answersByUid.value[questionUid]?.isMarked)
    updateLocalAnswer(questionUid, {
      isMarked: !current
    })
    scheduleSave(questionUid, 120)
  }

  async function flushPendingSaves() {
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
    currentSaveMessage,
    timedOutSubmissionTriggered,
    loadSession,
    selectQuestion,
    goPrev,
    goNext,
    selectChoice,
    updateSubjectiveAnswer,
    toggleMark,
    flushPendingSaves,
    submit,
    markTimedOutSubmissionTriggered,
    clearTimedOutSubmissionTriggered
  }
}
