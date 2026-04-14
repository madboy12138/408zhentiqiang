import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAdminAuthStore } from '../../../stores/admin/useAdminAuthStore'
import { getAuthoringMetadata } from '../../../repositories/adminAuthoringRepository'
import { normalizeExamCode } from '../../utils/examConfig'
import { useAuthoringDraftModel } from './useAuthoringDraftModel'
import { useAuthoringEditorModel } from './useAuthoringEditorModel'
import { useAuthoringMediaModel } from './useAuthoringMediaModel'
import { useAuthoringPreviewPublishModel } from './useAuthoringPreviewPublishModel'
import { useAuthoringRubricModel } from './useAuthoringRubricModel'
import { useAuthoringSearchModel } from './useAuthoringSearchModel'

export function useAdminAuthoringPage() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAdminAuthStore()
  const questionTypeMetadata = ref([])
  const errorText = ref('')
  const successText = ref('')

  const activeExamCode = computed(() => normalizeExamCode(route.query?.exam))
  const hasSelectedExam = computed(() => Boolean(activeExamCode.value))

  function clearFeedback() {
    errorText.value = ''
    successText.value = ''
  }

  function setMessage(type, text) {
    if (type === 'error') {
      errorText.value = text
      successText.value = ''
      return
    }
    successText.value = text
    errorText.value = ''
  }

  async function handleAuthFailure(error, fallbackMessage) {
    if (error?.status !== 401 && error?.status !== 403) return false
    await auth.handleAuthExpired(error?.message || fallbackMessage)
    return true
  }

  const draftModel = useAuthoringDraftModel({
    activeExamCode,
    questionTypeMetadata
  })
  const mediaModel = useAuthoringMediaModel({
    auth,
    draftModel,
    clearFeedback,
    setMessage
  })
  const editorModel = useAuthoringEditorModel({
    draftModel,
    mediaModel
  })
  const rubricModel = useAuthoringRubricModel({
    auth,
    draftModel,
    clearFeedback,
    setMessage,
    handleAuthFailure
  })

  let previewModel
  const searchModel = useAuthoringSearchModel({
    auth,
    activeExamCode,
    hasSelectedExam,
    draftModel,
    clearFeedback,
    setMessage,
    handleAuthFailure,
    onLoadedResponse(response) {
      draftModel.applyQuestionToForm(response.question)
      previewModel.applyLoadedResponse(response)
      rubricModel.clearRubricArtifacts()
      draftModel.pointSearchQuery = ''
    }
  })
  previewModel = useAuthoringPreviewPublishModel({
    auth,
    draftModel,
    errorText,
    successText,
    clearFeedback,
    setMessage,
    handleAuthFailure,
    syncResultItem: searchModel.syncResultItem
  })

  async function loadAuthoringMetadata(section = '') {
    if (!draftModel.hasDraftExam) {
      questionTypeMetadata.value = []
      return
    }

    try {
      const response = await getAuthoringMetadata(
        {
          examCode: draftModel.form.examCode,
          section: String(section || '').trim()
        },
        auth.accessToken.value
      )
      questionTypeMetadata.value = Array.isArray(response?.items) ? response.items : []
    } catch (error) {
      questionTypeMetadata.value = []
      if (await handleAuthFailure(error, '登录已过期，请重新进入管理台')) return
      setMessage('error', error?.message || '题型元数据读取失败，请稍后重试')
    }
  }

  function resetEditorState(nextExamCode = activeExamCode.value) {
    draftModel.resetForm(nextExamCode)
    previewModel.resetPreview()
    rubricModel.clearRubricArtifacts()
    editorModel.clearFocusSection()
    clearFeedback()
  }

  function updateExamQuery(nextExamCode) {
    const nextQuery = {
      ...route.query
    }

    if (nextExamCode) {
      nextQuery.exam = nextExamCode
    } else {
      delete nextQuery.exam
    }

    router.replace({
      path: route.path,
      query: nextQuery
    })
  }

  function handleSearchExamChange(event) {
    updateExamQuery(String(event?.target?.value || '').trim())
  }

  function handleDraftExamChange(event) {
    const nextExamCode = String(event?.target?.value || '').trim()
    const changed = draftModel.setDraftExamCode(nextExamCode)
    if (changed) {
      previewModel.resetPreview()
      rubricModel.clearRubricArtifacts()
      clearFeedback()
    }
    updateExamQuery(nextExamCode)
  }

  watch(
    () => activeExamCode.value,
    (examCode, previousExamCode) => {
      if (examCode === previousExamCode) return
      searchModel.filters.section = ''
      searchModel.items = []
      if (draftModel.identityLocked || normalizeExamCode(draftModel.form.examCode) !== normalizeExamCode(examCode)) {
        resetEditorState(examCode)
      }
    },
    { immediate: true }
  )

  watch(
    () => [draftModel.form.examCode, draftModel.form.section],
    ([examCode, section], [previousExamCode, previousSection] = []) => {
      if (examCode === previousExamCode && section === previousSection) return
      if (!examCode) {
        questionTypeMetadata.value = []
        return
      }
      loadAuthoringMetadata(section)
    },
    { immediate: true }
  )

  return reactive({
    searchModel,
    draftModel,
    previewModel,
    rubricModel,
    mediaModel,
    editorModel,
    resetEditorState,
    handleSearchExamChange,
    handleDraftExamChange
  })
}
