import { computed, reactive } from 'vue'
import {
  MAX_CHOICE_OPTIONS,
  createDefaultDraftForm,
  createDefaultOptions,
  optionAlphabet,
  useAdminQuestionDraftForm
} from '../useAdminQuestionDraftForm'
import {
  ADMIN_EXAM_OPTIONS,
  getExamName,
  normalizeExamCode
} from '../../utils/examConfig'
import {
  createEmptyGradingRubric,
  createEmptyGradingRubricDraft
} from '../../utils/gradingRubric'

export function useAuthoringDraftModel({ activeExamCode, questionTypeMetadata }) {
  const formModel = useAdminQuestionDraftForm({
    includeOverwrite: true,
    examCodeRef: activeExamCode,
    questionTypeMetadataRef: questionTypeMetadata,
    syncExamCodeRef: false
  })

  const {
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    selectedPointEntries,
    pointSearchQuery,
    filteredPointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    isBlank,
    sectionOptions,
    questionTypeOptions,
    answerTypeOptions,
    ensureAnswerStillValid,
    replaceOptions,
    setExamCode,
    buildPayload,
    applyQuestionToForm,
    setSubQuestionsFromItems,
    questionTypeLabel,
    sectionLabel,
    getAnswerTypeLabel
  } = formModel

  const selectedQuestionUid = computed(() => String(form.questionUid || '').trim())
  const identityLocked = computed(() => Boolean(selectedQuestionUid.value))
  const hasDraftExam = computed(() => Boolean(normalizeExamCode(form.examCode)))
  const draftExamName = computed(() => getExamName(form.examCode))

  function resetForm(nextExamCode = activeExamCode.value) {
    Object.assign(form, createDefaultDraftForm({ includeOverwrite: true, examCode: nextExamCode }))
    form.gradingRubric = createEmptyGradingRubric('published', { questionType: form.questionType })
    form.gradingRubricDraft = createEmptyGradingRubricDraft({ questionType: form.questionType })
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = ''
    pointSearchQuery.value = ''
  }

  function setDraftExamCode(nextExamCode) {
    if (identityLocked.value) return false
    const normalizedExamCode = normalizeExamCode(nextExamCode)
    if (normalizedExamCode === normalizeExamCode(form.examCode)) return false
    setExamCode(normalizedExamCode)
    return true
  }

  function addOption() {
    if (options.length >= MAX_CHOICE_OPTIONS) return
    options.push({ key: optionAlphabet[options.length], text: '' })
    ensureAnswerStillValid()
  }

  function removeOption(index) {
    if (options.length <= 2) return
    const next = options.filter((_, itemIndex) => itemIndex !== index).map((item) => ({ text: item.text }))
    replaceOptions(next, Math.max(next.length, 2))
  }

  function togglePoint(pointId) {
    const nextSet = new Set(pointIds.value)
    if (nextSet.has(pointId)) nextSet.delete(pointId)
    else nextSet.add(pointId)
    form.pointIdsText = Array.from(nextSet).join(', ')
  }

  return reactive({
    MAX_CHOICE_OPTIONS,
    examOptions: ADMIN_EXAM_OPTIONS,
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    selectedPointEntries,
    pointSearchQuery,
    filteredPointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    isBlank,
    sectionOptions,
    questionTypeOptions,
    answerTypeOptions,
    selectedQuestionUid,
    identityLocked,
    hasDraftExam,
    draftExamName,
    ensureAnswerStillValid,
    replaceOptions,
    buildPayload,
    applyQuestionToForm,
    setSubQuestionsFromItems,
    resetForm,
    setDraftExamCode,
    addOption,
    removeOption,
    togglePoint,
    questionTypeLabel,
    sectionLabel,
    answerTypeLabel: getAnswerTypeLabel
  })
}
