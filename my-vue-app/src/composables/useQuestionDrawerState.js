import { computed, onBeforeUnmount, ref, watch } from 'vue'

export function useQuestionDrawerState(props, emit, { ensureMarkdownRuntime }) {
  const starPop = ref(false)
  const selectedOption = ref('')
  const isSubmitted = ref(false)
  const showExplanation = ref(false)
  const masteredToastVisible = ref(false)
  const activeTab = ref('content')
  const subjectiveDraftText = ref('')
  const wrongBookGraduationDismissed = ref(false)
  const SUBJECTIVE_MAX_LENGTH = 5000
  let masteredToastTimer = null

  const correctAnswer = computed(() => props.question?.answer || '')
  const isCorrect = computed(() => selectedOption.value === correctAnswer.value)
  const explanationToggleText = computed(() => (showExplanation.value ? '收起解析' : '查看解析'))
  const explanationPanelId = computed(() => `question-analysis-${props.question?.questionUid || props.question?.id || 'empty'}`)
  const isPracticeMode = computed(() => props.mode === 'practice')
  const isSubjectiveQuestion = computed(() => props.question?.type === 'subjective')
  const submitActionText = computed(() => {
    if (!props.isLoggedIn) return '登录后作答'
    return isSubjectiveQuestion.value ? '提交作答' : '提交答案'
  })
  const canOpenDiscussion = computed(() => props.isLoggedIn && isSubmitted.value)
  const contentPanelId = computed(() => `question-tabpanel-content-${props.question?.questionUid || props.question?.id || 'empty'}`)
  const discussionPanelId = computed(() => `question-tabpanel-discussion-${props.question?.questionUid || props.question?.id || 'empty'}`)
  const normalizedSubjectiveAnswer = computed(() => String(props.subjectiveAnswer || ''))
  const subjectiveCharacterCount = computed(() => subjectiveDraftText.value.length)
  const latestSubmissionAttemptCount = computed(() => Math.max(Number(props.submissionMeta?.attemptCount || 0), 0))
  const latestSubmissionTimeText = computed(() => {
    const submittedAt = Number(props.submissionMeta?.submittedAt || 0)
    if (!submittedAt) return ''

    try {
      return new Intl.DateTimeFormat('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
      }).format(submittedAt)
    } catch {
      return ''
    }
  })
  const hasLatestSubjectiveAnswer = computed(() => normalizedSubjectiveAnswer.value.trim().length > 0)
  const hasSubjectiveDraftChanges = computed(() => subjectiveDraftText.value.trim() !== normalizedSubjectiveAnswer.value.trim())
  const subjectiveDraftHint = computed(() => {
    if (!props.isLoggedIn) return '登录后可记录主观题作答与复盘过程。'
    if (!hasLatestSubjectiveAnswer.value) return '支持多次提交，系统会保留最近一次作答。'
    if (hasSubjectiveDraftChanges.value) return '你已修改作答内容，再次提交后会覆盖最近一次提交。'
    return '当前文本与最近一次提交保持一致。'
  })
  const subjectiveSubmissionSummary = computed(() => {
    const pieces = []
    if (latestSubmissionAttemptCount.value > 0) {
      pieces.push(`第 ${latestSubmissionAttemptCount.value} 次作答`)
    }
    if (latestSubmissionTimeText.value) {
      pieces.push(`最近提交于 ${latestSubmissionTimeText.value}`)
    }
    return pieces.join(' · ') || '最近一次主观题作答'
  })
  const canResubmitSubjective = computed(() => {
    if (!props.isLoggedIn || !isSubjectiveQuestion.value || !isSubmitted.value) return false
    return subjectiveDraftText.value.trim().length > 0 && hasSubjectiveDraftChanges.value
  })
  const shouldSuggestWrongBookRemoval = computed(() => props.isLoggedIn && props.isWrongCollected && props.selectedTag === '熟练')
  const showWrongBookGraduationPrompt = computed(
    () => shouldSuggestWrongBookRemoval.value && !wrongBookGraduationDismissed.value
  )
  const submitDisabled = computed(() => {
    if (!props.isLoggedIn) return false
    if (!props.question) return true
    if (props.question.type === 'choice') return !selectedOption.value
    if (props.question.type === 'subjective') return !subjectiveDraftText.value.trim()
    return isSubmitted.value
  })

  function clearMasteredToastTimer() {
    if (!masteredToastTimer) return
    clearTimeout(masteredToastTimer)
    masteredToastTimer = null
  }

  function triggerStarPop() {
    starPop.value = false
    requestAnimationFrame(() => {
      starPop.value = true
      setTimeout(() => {
        starPop.value = false
      }, 240)
    })
  }

  function resetMasteredToast() {
    masteredToastVisible.value = false
    clearMasteredToastTimer()
  }

  function chooseOption(optionKey) {
    if (!props.isLoggedIn || isSubmitted.value) return
    selectedOption.value = optionKey
    emit('select-option', optionKey)
  }

  function handleSubmit() {
    if (!props.isLoggedIn) {
      emit('require-login')
      return
    }
    if (submitDisabled.value) return

    isSubmitted.value = true
    showExplanation.value = true

    if (isPracticeMode.value && isCorrect.value) {
      masteredToastVisible.value = true
      clearMasteredToastTimer()
      masteredToastTimer = setTimeout(() => {
        masteredToastVisible.value = false
        masteredToastTimer = null
      }, 2200)
    }

    emit('submit-answer', {
      subjectiveAnswer: isSubjectiveQuestion.value ? subjectiveDraftText.value.trim() : ''
    })
  }

  function handleSubjectiveInput(payload) {
    if (!props.isLoggedIn) {
      emit('require-login')
      return
    }

    const rawText = typeof payload === 'string' ? payload : String(payload?.target?.value || '')
    const nextText = rawText.slice(0, SUBJECTIVE_MAX_LENGTH)
    subjectiveDraftText.value = nextText
    emit('update-subjective-draft', nextText)
  }

  function dismissWrongBookGraduationPrompt() {
    wrongBookGraduationDismissed.value = true
  }

  function removeFromWrongBookByMastery() {
    if (!props.isWrongCollected) return
    wrongBookGraduationDismissed.value = true
    emit('toggle-wrong')
  }

  function toggleExplanation() {
    if (!isSubmitted.value) return
    showExplanation.value = !showExplanation.value
    emit('toggle-analysis')
  }

  function switchTab(nextTab) {
    if (nextTab === 'discussion' && canOpenDiscussion.value) {
      activeTab.value = 'discussion'
      return
    }
    activeTab.value = 'content'
  }

  function initializeLocalStateByMode() {
    resetMasteredToast()

    if (isSubjectiveQuestion.value) {
      subjectiveDraftText.value = String(props.subjectiveDraft || props.subjectiveAnswer || '')
    } else {
      subjectiveDraftText.value = ''
    }

    if (props.mode === 'practice') {
      selectedOption.value = ''
      isSubmitted.value = false
      showExplanation.value = false
      return
    }

    selectedOption.value = props.selectedOption || ''
    isSubmitted.value = Boolean(props.submitted)
    showExplanation.value = Boolean(props.showAnalysis)
  }

  onBeforeUnmount(() => {
    clearMasteredToastTimer()
  })

  watch(
    () => props.isWrongCollected,
    (next, prev) => {
      if (!next || prev === next) return
      triggerStarPop()
    }
  )

  watch(
    () => [props.question?.questionUid, props.mode],
    () => {
      if (!props.question) return
      activeTab.value = 'content'
      wrongBookGraduationDismissed.value = false
      initializeLocalStateByMode()
    },
    { immediate: true }
  )

  watch(
    () => [props.question?.questionUid, props.subjectiveDraft, props.subjectiveAnswer],
    () => {
      if (!props.question || props.question.type !== 'subjective') return

      const nextText = String(props.subjectiveDraft || props.subjectiveAnswer || '')
      if (nextText === subjectiveDraftText.value) return
      subjectiveDraftText.value = nextText
    },
    { immediate: true }
  )

  watch(
    () => props.isOpen,
    (open) => {
      if (!open) return
      activeTab.value = 'content'
      ensureMarkdownRuntime()
    },
    { immediate: true }
  )

  watch(
    canOpenDiscussion,
    (enabled) => {
      if (enabled) return
      activeTab.value = 'content'
    },
    { immediate: true }
  )

  watch(
    () => props.selectedOption,
    (next) => {
      if (props.mode === 'practice') return
      selectedOption.value = next || ''
    },
    { immediate: true }
  )

  watch(
    () => props.showAnalysis,
    (next) => {
      if (props.mode === 'practice') return
      showExplanation.value = Boolean(next)
    },
    { immediate: true }
  )

  watch(
    () => props.submitted,
    (next, prev) => {
      if (props.mode === 'practice') return
      isSubmitted.value = Boolean(next)
      if (next && !prev) {
        showExplanation.value = true
      }
    },
    { immediate: true }
  )

  watch(
    () => [props.selectedTag, props.isWrongCollected],
    ([tag, collected], [prevTag, prevCollected] = []) => {
      if (!collected || tag !== '熟练') {
        wrongBookGraduationDismissed.value = false
        return
      }

      if (tag === '熟练' && (prevTag !== '熟练' || !prevCollected)) {
        wrongBookGraduationDismissed.value = false
      }
    },
    { immediate: true }
  )

  return {
    SUBJECTIVE_MAX_LENGTH,
    starPop,
    selectedOption,
    isSubmitted,
    showExplanation,
    masteredToastVisible,
    correctAnswer,
    isCorrect,
    explanationToggleText,
    explanationPanelId,
    isSubjectiveQuestion,
    submitActionText,
    activeTab,
    canOpenDiscussion,
    contentPanelId,
    discussionPanelId,
    subjectiveDraftText,
    normalizedSubjectiveAnswer,
    subjectiveCharacterCount,
    hasLatestSubjectiveAnswer,
    subjectiveDraftHint,
    subjectiveSubmissionSummary,
    canResubmitSubjective,
    showWrongBookGraduationPrompt,
    submitDisabled,
    chooseOption,
    handleSubmit,
    handleSubjectiveInput,
    dismissWrongBookGraduationPrompt,
    removeFromWrongBookByMastery,
    toggleExplanation,
    switchTab
  }
}
