import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { questionUsesOptionSelection, questionUsesTextSubmission } from '../question-types/registry'

// 题目抽屉的本地交互状态集中在这里维护：题签切换、主观题草稿、
// 解析展开、点赞动画和“已掌握”提示都由这一层统一编排。

export function useQuestionDrawerState(props, emit, { ensureMarkdownRuntime }) {
  const starPop = ref(false)
  const masteredToastVisible = ref(false)
  const activeTab = ref('content')
  const subjectiveDraftText = ref('')
  const SUBJECTIVE_MAX_LENGTH = 5000
  let masteredToastTimer = null

  const selectedOption = computed(() => String(props.selectedOption || ''))
  const isSubmitted = computed(() => Boolean(props.submitted))
  const showExplanation = computed(() => Boolean(props.showAnalysis))
  const correctAnswer = computed(() => props.question?.answer || '')
  const isCorrect = computed(() => selectedOption.value === correctAnswer.value)
  const explanationToggleText = computed(() => (showExplanation.value ? '收起解析' : '查看解析'))
  const explanationPanelId = computed(() => `question-analysis-${props.question?.questionUid || props.question?.id || 'empty'}`)
  const isPracticeMode = computed(() => props.mode === 'practice')
  const usesOptionSelection = computed(() => questionUsesOptionSelection(props.question?.type))
  const usesTextSubmission = computed(() => questionUsesTextSubmission(props.question?.type))
  const submitActionText = computed(() => {
    if (!props.isLoggedIn) return '登录后作答'
    return usesTextSubmission.value ? '提交作答' : '提交答案'
  })
  const canOpenDiscussion = computed(() => {
    if (!props.isLoggedIn) return false
    if (isSubmitted.value) return true
    if (Number(props.submissionMeta?.attemptCount || 0) > 0) return true
    return String(props.subjectiveAnswer || '').trim().length > 0
  })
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
    // 主观题提示语围绕“是否登录、是否已有提交、当前是否改动草稿”三类状态切换，
    // 避免在抽屉里额外铺一堆提示逻辑。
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
    if (!props.isLoggedIn || !usesTextSubmission.value || !isSubmitted.value) return false
    return subjectiveDraftText.value.trim().length > 0 && hasSubjectiveDraftChanges.value
  })
  const submitDisabled = computed(() => {
    if (!props.isLoggedIn) return false
    if (!props.question) return true
    if (usesOptionSelection.value) return !selectedOption.value
    if (usesTextSubmission.value) return !subjectiveDraftText.value.trim()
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
    emit('select-option', optionKey)
  }

  function handleSubmit() {
    if (!props.isLoggedIn) {
      emit('require-login')
      return
    }
    if (submitDisabled.value) return

    // “已掌握”提示只在练习模式且本次答案正确时出现，
    // 复盘模式或主观题提交通路都不触发这类即时反馈。
    if (isPracticeMode.value && isCorrect.value) {
      masteredToastVisible.value = true
      clearMasteredToastTimer()
      masteredToastTimer = setTimeout(() => {
        masteredToastVisible.value = false
        masteredToastTimer = null
      }, 2200)
    }

    emit('submit-answer', {
      subjectiveAnswer: usesTextSubmission.value ? subjectiveDraftText.value.trim() : ''
    })
  }

  function handleSubjectiveInput(payload) {
    if (!props.isLoggedIn) {
      emit('require-login')
      return
    }

    // 抽屉内先裁剪长度再同步到外层 store，保证组件和全局状态的字数限制一致。
    const rawText = typeof payload === 'string' ? payload : String(payload?.target?.value || '')
    const nextText = rawText.slice(0, SUBJECTIVE_MAX_LENGTH)
    subjectiveDraftText.value = nextText
    emit('update-subjective-draft', nextText)
  }

  function toggleExplanation() {
    if (!isSubmitted.value) return
    emit('toggle-analysis')
  }

  function switchTab(nextTab) {
    if (nextTab === 'discussion' && canOpenDiscussion.value) {
      activeTab.value = 'discussion'
      return
    }
    activeTab.value = 'content'
  }

  function syncSubjectiveDraftFromProps() {
    if (!usesTextSubmission.value) {
      subjectiveDraftText.value = ''
      return
    }

    // 草稿优先级是“当前本地草稿 > 最近一次已提交答案”，这样切题或重开抽屉时
    // 既能保留未提交编辑，也能在无草稿时回显历史作答。
    const nextText = String(props.subjectiveDraft || props.subjectiveAnswer || '')
    if (nextText !== subjectiveDraftText.value) {
      subjectiveDraftText.value = nextText
    }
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
      // 切题或模式变化时重置局部 UI，但不主动清空外层保存的作答结果。
      activeTab.value = 'content'
      resetMasteredToast()
      syncSubjectiveDraftFromProps()
    },
    { immediate: true }
  )

  watch(
    () => [props.question?.questionUid, props.subjectiveDraft, props.subjectiveAnswer],
    () => {
      syncSubjectiveDraftFromProps()
    },
    { immediate: true }
  )

  watch(
    () => props.isOpen,
    (open) => {
      if (!open) return
      activeTab.value = 'content'
      // 抽屉真正打开时再确保 Markdown 运行时就绪，避免无谓初始化开销。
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
    submitDisabled,
    chooseOption,
    handleSubmit,
    handleSubjectiveInput,
    toggleExplanation,
    switchTab
  }
}
