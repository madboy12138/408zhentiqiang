import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useExamReviewWrongBook } from '../useExamReviewWrongBook'
import { useMarkdownRuntime } from '../useMarkdownRuntime'
import { normalizeExamCode } from '../../router/examRouteContext'
import {
  buildReviewViewModel,
  getQuestionReviewComponent,
  getQuestionTypeLabel
} from '../../question-types/registry'
import { useExamReviewStore } from '../../stores/useExamReviewStore'
import { useWrongBookStore } from '../../stores/useWrongBookStore'
import ChoiceReviewPanel from '../../components/review/ChoiceReviewPanel.vue'
import SubjectiveReviewPanel from '../../components/review/SubjectiveReviewPanel.vue'
import {
  optionState as resolveOptionState,
  optionStateIcon as resolveOptionStateIcon,
  shouldUseCompactOptionLayout
} from '../../utils/examReviewPresentation'
import {
  buildMockExamLandingLocation,
  buildMockExamReviewLocation,
  buildMockExamResultLocation,
  resolveMockExamContextYear
} from '../../router/mockExamRouteContext'
import { navigateBackOrReplace } from '../../router/backNavigation'
import { retryExamSubjectiveAnswerOcr } from '../../repositories/examRepository'

export function useExamReviewPage(props, emit) {
  const route = useRoute()
  const router = useRouter()
  const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()
  const reviewStore = useExamReviewStore()
  const wrongBookStore = useWrongBookStore()
  const selectedExamCode = computed(() => normalizeExamCode(route.query?.exam))
  const reviewComponentMap = { ChoiceReviewPanel, SubjectiveReviewPanel }
  const retryingSubjectiveOcr = ref(false)
  const retrySubjectiveOcrErrorText = ref('')

  const {
    actionErrorText,
    canBatchAddToWrongBook,
    collectAddableObjectiveWrongItems,
    clearActionError,
    isBatchAddingWrongBook,
    isSavingWrongBook,
    isInWrongBook,
    wrongBookBatchButtonLabel,
    wrongBookButtonLabel,
    syncWrongBookState,
    addSingleToWrongBook,
    addObjectiveWrongItemsToWrongBook
  } = useExamReviewWrongBook({
    wrongBookStore,
    examCode: selectedExamCode.value,
    onUpdated(payload) {
      emit('wrong-book-updated', payload)
    }
  })

  const { loading, errorText, summary, reviewItems, selectedItem } = reviewStore
  const contextYear = computed(() => {
    return resolveMockExamContextYear({
      sessionYear: reviewStore.reviewPayload.value?.session?.year,
      routeYear: route.query.year
    })
  })

  const reviewScopeLabel = computed(() => {
    if (props.scope === 'all') return '全卷解析'
    if (props.scope === 'wrong_only') return '仅错题解析'
    return '待复盘题'
  })

  const useCompactOptionsLayout = computed(() => shouldUseCompactOptionLayout(selectedItem.value))
  const selectedItemTypeLabel = computed(() => getQuestionTypeLabel(selectedItem.value?.type))
  const selectedItemReviewModel = computed(() => buildReviewViewModel(selectedItem.value || {}))
  const selectedItemReviewSections = computed(() => selectedItemReviewModel.value?.contentSections || [])
  const objectiveWrongBookBatchButtonLabel = computed(() => wrongBookBatchButtonLabel(reviewItems.value))
  const canAddObjectiveWrongBookBatch = computed(() => canBatchAddToWrongBook(reviewItems.value))
  const objectiveWrongBookBatchAddableCount = computed(() => collectAddableObjectiveWrongItems(reviewItems.value).length)
  const shouldShowBatchWrongBookAction = computed(() => objectiveWrongBookBatchAddableCount.value > 1)
  const shouldCollapseReviewRail = computed(() => reviewItems.value.length <= 1)
  const selectedItemReviewComponent = computed(
    () => reviewComponentMap[getQuestionReviewComponent(selectedItem.value?.type)] || SubjectiveReviewPanel
  )
  const canRetrySelectedSubjectiveOcr = computed(() =>
    selectedItem.value?.type === 'subjective' &&
    selectedItem.value?.subjectiveAnswerMode === 'image' &&
    selectedItem.value?.subjectiveOcrStatus === 'failed'
  )
  const selectedItemReviewComponentProps = computed(() => {
    if (!selectedItem.value) return {}
    if (selectedItemReviewComponent.value === ChoiceReviewPanel) {
      return {
        item: selectedItem.value,
        compact: useCompactOptionsLayout.value,
        renderMarkdown,
        optionState,
        optionStateIcon
      }
    }
    return {
      sections: selectedItemReviewSections.value,
      renderMarkdown
    }
  })
  let refreshTimer = null

  const hasActiveSubjectiveGrading = computed(() =>
    reviewItems.value.some((item) => ['pending', 'processing'].includes(String(item?.gradingStatus || '')))
  )

  function optionState(optionKey) {
    return resolveOptionState(selectedItem.value, optionKey)
  }

  function optionStateIcon(optionKey) {
    return resolveOptionStateIcon(selectedItem.value, optionKey)
  }

  function normalizeRouteToken(value) {
    return String(Array.isArray(value) ? value[0] : value || '').trim()
  }

  function resolveRouteQuestionUid() {
    return normalizeRouteToken(route.query.questionUid)
  }

  function buildCurrentReviewLocation(questionUid = '') {
    return buildMockExamReviewLocation(props.sessionId, {
      scope: props.scope,
      from: normalizeRouteToken(route.query.from) || 'landing',
      year: contextYear.value,
      examCode: selectedExamCode.value,
      questionUid
    })
  }

  function syncRouteQuestionUid(questionUid) {
    const normalizedQuestionUid = String(questionUid || '').trim()
    if (!normalizedQuestionUid) return
    if (resolveRouteQuestionUid() === normalizedQuestionUid) return
    router.replace(buildCurrentReviewLocation(normalizedQuestionUid))
  }

  function applyRouteQuestionTarget(items = reviewItems.value) {
    const routeQuestionUid = resolveRouteQuestionUid()
    if (!routeQuestionUid) {
      const fallbackQuestionUid = String(selectedItem.value?.questionUid || (items[0]?.questionUid || '')).trim()
      if (fallbackQuestionUid) {
        syncRouteQuestionUid(fallbackQuestionUid)
      }
      return
    }

    const hasTarget = (Array.isArray(items) ? items : []).some((item) => item.questionUid === routeQuestionUid)
    if (hasTarget) {
      if (selectedItem.value?.questionUid !== routeQuestionUid) {
        reviewStore.selectItem(routeQuestionUid)
      }
      clearActionError()
      return
    }

    const fallbackQuestionUid = String(items[0]?.questionUid || '').trim()
    if (fallbackQuestionUid) {
      reviewStore.selectItem(fallbackQuestionUid)
      syncRouteQuestionUid(fallbackQuestionUid)
    }
  }

  async function loadReviewWorkspace() {
    clearActionError()
    try {
      const reviewPayload = await reviewStore.load({
        sessionId: props.sessionId,
        examCode: selectedExamCode.value,
        scope: props.scope,
        onLoad: syncWrongBookState
      })
      applyRouteQuestionTarget(reviewPayload?.items || [])
    } catch {
      // Error state is already exposed through the review store.
    }
  }

  function clearRefreshTimer() {
    if (!refreshTimer) return
    window.clearTimeout(refreshTimer)
    refreshTimer = null
  }

  function scheduleAutoRefresh() {
    clearRefreshTimer()
    if (!hasActiveSubjectiveGrading.value) return
    refreshTimer = window.setTimeout(() => {
      loadReviewWorkspace()
    }, 4000)
  }

  function handleSelectItem(questionUid) {
    reviewStore.selectItem(questionUid)
    syncRouteQuestionUid(questionUid)
    retrySubjectiveOcrErrorText.value = ''
    clearActionError()
  }

  async function addObjectiveWrongBookBatch() {
    await addObjectiveWrongItemsToWrongBook(reviewItems.value)
  }

  async function retrySelectedSubjectiveOcr() {
    const questionUid = String(selectedItem.value?.questionUid || '')
    if (!props.sessionId || !questionUid || retryingSubjectiveOcr.value) return
    retrySubjectiveOcrErrorText.value = ''
    retryingSubjectiveOcr.value = true
    try {
      await retryExamSubjectiveAnswerOcr(props.sessionId, questionUid, selectedExamCode.value)
      await loadReviewWorkspace()
    } catch (error) {
      retrySubjectiveOcrErrorText.value = error?.message || '重新识别作答图片失败，请稍后重试'
    } finally {
      retryingSubjectiveOcr.value = false
    }
  }

  function handleBack() {
    if (String(route.query.from || 'landing') === 'result') {
      navigateBackOrReplace(router, buildMockExamResultLocation(props.sessionId, contextYear.value, selectedExamCode.value))
      return
    }
    navigateBackOrReplace(router, buildMockExamLandingLocation(contextYear.value, selectedExamCode.value))
  }

  onMounted(() => {
    ensureMarkdownRuntime()
  })

  onBeforeUnmount(() => {
    clearRefreshTimer()
    reviewStore.reset()
    clearActionError()
  })

  watch(
    () => [props.sessionId, props.scope, selectedExamCode.value],
    () => {
      loadReviewWorkspace()
    },
    { immediate: true }
  )

  watch(
    () => route.query.questionUid,
    () => {
      applyRouteQuestionTarget()
    }
  )

  watch(
    () => selectedItem.value?.questionUid,
    () => {
      ensureMarkdownRuntime()
    }
  )

  watch(
    () => hasActiveSubjectiveGrading.value,
    () => {
      scheduleAutoRefresh()
    },
    { immediate: true }
  )

  return {
    actionErrorText,
    addObjectiveWrongBookBatch,
    addSingleToWrongBook,
    canAddObjectiveWrongBookBatch,
    canRetrySelectedSubjectiveOcr,
    errorText,
    handleBack,
    handleSelectItem,
    isAddingObjectiveWrongBookBatch: isBatchAddingWrongBook,
    isInWrongBook,
    isSavingWrongBook,
    isRetryingSubjectiveOcr: retryingSubjectiveOcr,
    loadReviewWorkspace,
    loading,
    objectiveWrongBookBatchButtonLabel,
    reviewItems,
    reviewScopeLabel,
    renderMarkdown,
    retrySelectedSubjectiveOcr,
    retrySubjectiveOcrErrorText,
    selectedItem,
    selectedItemReviewComponent,
    selectedItemReviewComponentProps,
    selectedItemReviewModel,
    selectedItemTypeLabel,
    shouldCollapseReviewRail,
    shouldShowBatchWrongBookAction,
    summary,
    wrongBookButtonLabel
  }
}
