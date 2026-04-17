import { computed, reactive, ref, watch } from 'vue'
import { getOrderedPointEntriesBySubject, getSyllabusPointName, getSyllabusSubjectNameByKey } from '../../data/questionBank/syllabus'
import {
  answerTypeUsesFormula,
  answerTypeUsesOptions,
  createQuestionDraftDefaults,
  getAnswerTypeLabel,
  getSectionLabel as resolveSectionLabel,
  getSectionOptions,
  getSectionTaxonomyKey,
  normalizeExamCode
} from '../utils/examConfig'
import {
  createEmptyGradingRubric,
  createEmptyGradingRubricDraft,
  normalizeGradingRubric,
  normalizeGradingRubricDraft
} from '../utils/gradingRubric'

export const optionAlphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
export const MAX_CHOICE_OPTIONS = 6

export function getDefaultYear() {
  return new Date().getFullYear()
}

export function createDefaultOptions(count = 4) {
  return optionAlphabet.slice(0, count).map((key) => ({ key, text: '' }))
}

export function normalizeSubQuestionItems(rawValue) {
  if (!Array.isArray(rawValue)) return []
  return rawValue
    .map((item, index) => {
      if (typeof item === 'string') {
        const stem = item.trim()
        return stem ? { id: index + 1, stem } : null
      }
      if (!item || typeof item !== 'object') return null
      const stem = String(item.stem || item.title || '').trim()
      if (!stem) return null
      const rawId = Number(item.id)
      return {
        id: Number.isInteger(rawId) && rawId > 0 ? rawId : index + 1,
        stem
      }
    })
    .filter(Boolean)
}

export function subQuestionItemsToText(rawValue) {
  return normalizeSubQuestionItems(rawValue).map((item) => item.stem).join('\n')
}

export function createDefaultDraftForm({ includeOverwrite = false, initialYear, examCode = '' } = {}) {
  const defaults = createQuestionDraftDefaults(examCode)
  const base = {
    questionUid: '',
    examCode: defaults.examCode,
    year: Number(initialYear) || getDefaultYear(),
    questionId: 1,
    answerType: '',
    questionType: '',
    section: defaults.section,
    score: defaults.score,
    title: '',
    pointIdsText: '',
    stem: '',
    analysis: '',
    answer: 'A',
    gradingRubric: createEmptyGradingRubric('published', { questionType: '' }),
    gradingRubricDraft: createEmptyGradingRubricDraft({ questionType: '' })
  }

  if (includeOverwrite) {
    return {
      ...base,
      overwrite: true
    }
  }

  return base
}

function normalizeQuestionTypeMetadataItems(rawValue) {
  return Array.isArray(rawValue)
    ? rawValue
      .map((item) => ({
        examCode: String(item?.examCode || '').trim(),
        sectionCode: String(item?.sectionCode || '').trim(),
        code: String(item?.code || '').trim(),
        label: String(item?.label || '').trim(),
        allowedAnswerTypes: Array.isArray(item?.allowedAnswerTypes)
          ? item.allowedAnswerTypes.map((value) => String(value || '').trim()).filter(Boolean)
          : []
      }))
      .filter((item) => item.code)
    : []
}

function buildQuestionTypeOptionsFromMetadata(metadataItems, examCode, sectionCode = '') {
  const normalizedExamCode = String(examCode || '').trim()
  const normalizedSectionCode = String(sectionCode || '').trim()
  const optionMap = new Map()
  normalizeQuestionTypeMetadataItems(metadataItems)
    .filter((item) => item.examCode === normalizedExamCode)
    .filter((item) => !normalizedSectionCode || item.sectionCode === normalizedSectionCode)
    .forEach((item) => {
      if (optionMap.has(item.code)) return
      optionMap.set(item.code, {
        value: item.code,
        label: item.label || item.code,
        allowedAnswerTypes: [...item.allowedAnswerTypes]
      })
    })
  return Array.from(optionMap.values())
}

function getMetadataQuestionTypeLabel(metadataItems, questionTypeCode) {
  const normalizedQuestionTypeCode = String(questionTypeCode || '').trim()
  return (
    normalizeQuestionTypeMetadataItems(metadataItems).find((item) => item.code === normalizedQuestionTypeCode)?.label ||
    normalizedQuestionTypeCode
  )
}

export function useAdminQuestionDraftForm({
  includeOverwrite = false,
  initialYear,
  examCodeRef,
  questionTypeMetadataRef,
  syncExamCodeRef = true
} = {}) {
  const form = reactive(createDefaultDraftForm({ includeOverwrite, initialYear, examCode: examCodeRef?.value }))
  const options = reactive(createDefaultOptions())
  const subQuestionText = ref('')
  const pointSearchQuery = ref('')

  const sectionOptions = computed(() => getSectionOptions(form.examCode))
  const questionTypeOptions = computed(() => {
    const metadataItems = normalizeQuestionTypeMetadataItems(questionTypeMetadataRef?.value)
    return buildQuestionTypeOptionsFromMetadata(metadataItems, form.examCode, form.section)
  })
  const answerTypeOptions = computed(() => {
    const metadataItems = normalizeQuestionTypeMetadataItems(questionTypeMetadataRef?.value)
    const metadataQuestionType = buildQuestionTypeOptionsFromMetadata(metadataItems, form.examCode, form.section)
      .find((item) => item.value === String(form.questionType || '').trim())
    if (!metadataQuestionType) return []
    return metadataQuestionType.allowedAnswerTypes.map((answerType) => ({
      value: answerType,
      label: getAnswerTypeLabel(answerType)
    }))
  })

  const pointIds = computed(() =>
    String(form.pointIdsText || '')
      .split(/[\s,，;；]+/)
      .map((item) => item.trim())
      .filter(Boolean)
  )

  const pointSuggestions = computed(() => {
    const taxonomyKey = getSectionTaxonomyKey(form.examCode, form.section)
    const syllabusSubject = getSyllabusSubjectNameByKey(taxonomyKey)
    return syllabusSubject ? getOrderedPointEntriesBySubject(syllabusSubject, { taxonomyKey }) : []
  })
  const selectedPointEntries = computed(() =>
    pointIds.value.map((pointId) => {
      const taxonomyKey = getSectionTaxonomyKey(form.examCode, form.section)
      const matchedPoint = pointSuggestions.value.find((item) => item.id === pointId)
      if (matchedPoint) return matchedPoint

      return {
        id: pointId,
        name: getSyllabusPointName(pointId, { taxonomyKey }),
        displayLabel: getSyllabusPointName(pointId, { taxonomyKey })
      }
    })
  )
  const filteredPointSuggestions = computed(() => {
    const query = String(pointSearchQuery.value || '')
      .trim()
      .toLowerCase()

    if (!query) {
      return pointSuggestions.value.slice(0, 8)
    }

    return pointSuggestions.value
      .filter((point) => {
        const haystack = [point.id, point.name, point.displayLabel, point.chapterName]
          .join(' ')
          .toLowerCase()
        return haystack.includes(query)
      })
      .slice(0, 12)
  })

  const subQuestions = computed(() =>
    normalizeSubQuestionItems(
      subQuestionText.value
        .split('\n')
        .map((line, index) => ({ id: index + 1, stem: line.trim() }))
    )
  )

  const choiceOptions = computed(() =>
    options
      .map((item) => ({ key: item.key, text: item.text }))
      .filter((item) => item.key.trim() && item.text.trim())
  )

  const availableAnswerKeys = computed(() => choiceOptions.value.filter((item) => item.text.trim()).map((item) => item.key))
  const isChoice = computed(() => answerTypeUsesOptions(form.answerType))
  const isBlank = computed(() => String(form.questionType || '').trim() === 'blank' || answerTypeUsesFormula(form.answerType))

  function ensureAnswerStillValid() {
    if (!isChoice.value) return
    if (!availableAnswerKeys.value.includes(form.answer)) {
      form.answer = availableAnswerKeys.value[0] || 'A'
    }
  }

  function replaceOptions(nextOptions, minimumCount = 4) {
    const sourceItems = Array.isArray(nextOptions) ? nextOptions : []
    const count = Math.max(Math.min(Math.max(sourceItems.length, minimumCount), MAX_CHOICE_OPTIONS), 2)
    const next = optionAlphabet.slice(0, count).map((key, index) => ({
      key,
      text: String(sourceItems[index]?.text || '')
    }))

    options.splice(0, options.length, ...next)
    ensureAnswerStillValid()
  }

  function syncExamSemantics() {
    const examCode = normalizeExamCode(form.examCode)
    if (!examCode) {
      form.examCode = ''
      form.section = ''
      form.questionType = ''
      form.answerType = ''
      return
    }

    if (form.examCode !== examCode) {
      form.examCode = examCode
    }

    const normalizedSection = String(form.section || '').trim()
    if (!sectionOptions.value.some((section) => section.value === normalizedSection)) {
      form.section = String(sectionOptions.value[0]?.value || '')
    }

    const normalizedQuestionType = String(form.questionType || '').trim()
    if (questionTypeOptions.value.length && !questionTypeOptions.value.some((questionType) => questionType.value === normalizedQuestionType)) {
      form.questionType = String(questionTypeOptions.value[0]?.value || '')
    }

    const normalizedAnswerType = String(form.answerType || '').trim()
    if (answerTypeOptions.value.length && !answerTypeOptions.value.some((answerType) => answerType.value === normalizedAnswerType)) {
      form.answerType = String(answerTypeOptions.value[0]?.value || '')
    }

    ensureAnswerStillValid()
  }

  function setExamCode(nextExamCode) {
    form.examCode = normalizeExamCode(nextExamCode)
    syncExamSemantics()
  }

  function buildPayload() {
    const payload = {
      questionUid: String(form.questionUid || '').trim(),
      examCode: String(form.examCode || '').trim(),
      year: Number(form.year),
      questionId: Number(form.questionId),
      answerType: String(form.answerType || '').trim(),
      questionType: String(form.questionType || '').trim(),
      section: String(form.section || '').trim(),
      score: Number(form.score),
      title: form.title.trim(),
      pointIds: pointIds.value,
      options: isChoice.value ? choiceOptions.value : [],
      answer: isChoice.value ? form.answer : '',
      stem: form.stem,
      analysis: form.analysis,
      subQuestions: isChoice.value || isBlank.value ? [] : subQuestions.value,
      gradingRubric: isChoice.value ? {} : normalizeGradingRubric(form.gradingRubric, 'published', { questionType: form.questionType }),
      gradingRubricDraft: isChoice.value ? {} : normalizeGradingRubricDraft(form.gradingRubricDraft, { questionType: form.questionType })
    }

    if (includeOverwrite) {
      payload.overwrite = Boolean(form.overwrite)
    }

    return payload
  }

  function applyQuestionToForm(question) {
    const nextExamCode = normalizeExamCode(question.examCode || form.examCode)
    const nextSection = String(question.section || '').trim()
    const nextQuestionType = String(question.questionType || '').trim()
    const nextAnswerType = String(question.answerType || '').trim()

    form.examCode = nextExamCode
    form.year = Number(question.year)
    form.questionId = Number(question.questionId)
    form.questionUid = String(question.questionUid || '')
    form.answerType = nextAnswerType
    form.questionType = nextQuestionType
    form.section = nextSection
    form.score = Number(question.score || 0)
    form.title = question.title || ''
    form.pointIdsText = Array.isArray(question.pointIds) ? question.pointIds.join(', ') : ''
    form.stem = question.stem || ''
    form.analysis = question.analysis || ''
    form.answer = question.answer || 'A'
    form.gradingRubric = normalizeGradingRubric(question.gradingRubric, 'published', { questionType: nextQuestionType })
    form.gradingRubricDraft = normalizeGradingRubricDraft(question.gradingRubricDraft, { questionType: nextQuestionType })

    if (includeOverwrite) {
      form.overwrite = true
    }

    if (answerTypeUsesOptions(nextAnswerType)) {
      replaceOptions(question.options || [], 4)
      subQuestionText.value = ''
      form.gradingRubric = createEmptyGradingRubric()
      form.gradingRubricDraft = createEmptyGradingRubricDraft()
    } else if (nextQuestionType === 'blank' || answerTypeUsesFormula(nextAnswerType)) {
      replaceOptions(createDefaultOptions(), 4)
      subQuestionText.value = ''
      form.answer = ''
      form.gradingRubric = normalizeGradingRubric(question.gradingRubric, 'published', { questionType: nextQuestionType })
      form.gradingRubricDraft = normalizeGradingRubricDraft(question.gradingRubricDraft, { questionType: nextQuestionType })
    } else {
      replaceOptions(createDefaultOptions(), 4)
      subQuestionText.value = subQuestionItemsToText(question.subQuestions)
    }

    syncExamSemantics()
    ensureAnswerStillValid()
  }

  function setSubQuestionsFromItems(items) {
    subQuestionText.value = subQuestionItemsToText(items)
  }

  function questionTypeLabel(examCode, questionType) {
    const metadataItems = normalizeQuestionTypeMetadataItems(questionTypeMetadataRef?.value)
    if (metadataItems.length) {
      return getMetadataQuestionTypeLabel(metadataItems, questionType)
    }
    return String(questionType || '').trim()
  }

  function sectionLabel(examCode, section) {
    return resolveSectionLabel(examCode, section)
  }

  if (syncExamCodeRef) {
    watch(
      () => examCodeRef?.value,
      (examCode) => {
        const normalizedExamCode = normalizeExamCode(examCode)
        if (normalizedExamCode === normalizeExamCode(form.examCode)) return
        form.examCode = normalizedExamCode
        syncExamSemantics()
      },
      { immediate: true }
    )
  }

  watch(
    () => [form.examCode, form.section, form.questionType],
    () => {
      syncExamSemantics()
    },
    { immediate: true }
  )

  watch(
    () => form.questionType,
    (questionType) => {
      if (answerTypeUsesOptions(form.answerType)) return
      form.gradingRubric = normalizeGradingRubric(form.gradingRubric, 'published', { questionType })
      form.gradingRubricDraft = normalizeGradingRubricDraft(form.gradingRubricDraft, { questionType })
    },
    { immediate: true }
  )

  return {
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
  }
}
