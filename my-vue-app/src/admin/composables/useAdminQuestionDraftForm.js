import { computed, reactive, ref } from 'vue'
import { getOrderedPointEntriesBySubject } from '../../data/questionBank/syllabus'

export const subjectNameMap = { ds: '数据结构', co: '组成原理', os: '操作系统', cn: '计算机网络' }
export const optionAlphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
export const MAX_CHOICE_OPTIONS = 6

export function getDefaultYear() {
  return new Date().getFullYear()
}

export function createDefaultOptions(count = 4) {
  return optionAlphabet.slice(0, count).map((key) => ({ key, text: '' }))
}

export function createDefaultDraftForm({ includeOverwrite = false, initialYear } = {}) {
  const base = {
    year: Number(initialYear) || getDefaultYear(),
    questionId: 1,
    type: 'choice',
    subject: 'ds',
    title: '',
    pointIdsText: '',
    stem: '',
    analysis: '',
    answer: 'A'
  }

  if (includeOverwrite) {
    return {
      ...base,
      overwrite: true
    }
  }

  return base
}

export function questionTypeLabel(type) {
  return type === 'subjective' ? '主观题' : '选择题'
}

export function subjectLabel(subject) {
  return subjectNameMap[subject] || subject
}

export function useAdminQuestionDraftForm({ includeOverwrite = false, initialYear } = {}) {
  const form = reactive(createDefaultDraftForm({ includeOverwrite, initialYear }))
  const options = reactive(createDefaultOptions())
  const subQuestionText = ref('')

  const pointIds = computed(() =>
    String(form.pointIdsText || '')
      .split(/[\s,，;；]+/)
      .map((item) => item.trim())
      .filter(Boolean)
  )

  const pointSuggestions = computed(() => getOrderedPointEntriesBySubject(subjectNameMap[form.subject] || ''))

  const subQuestions = computed(() =>
    subQuestionText.value
      .split('\n')
      .map((line, index) => ({ id: index + 1, stem: line.trim() }))
      .filter((item) => item.stem)
  )

  const choiceOptions = computed(() =>
    options
      .map((item) => ({ key: item.key, text: item.text }))
      .filter((item) => item.key.trim() || item.text.trim())
  )

  const availableAnswerKeys = computed(() => choiceOptions.value.filter((item) => item.text.trim()).map((item) => item.key))
  const isChoice = computed(() => form.type === 'choice')

  function ensureAnswerStillValid() {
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

  function buildPayload() {
    const payload = {
      year: Number(form.year),
      questionId: Number(form.questionId),
      type: form.type,
      subject: form.subject,
      title: form.title.trim(),
      pointIds: pointIds.value,
      options: isChoice.value ? choiceOptions.value : [],
      answer: isChoice.value ? form.answer : '',
      stem: form.stem,
      analysis: form.analysis,
      subQuestions: isChoice.value ? [] : subQuestions.value
    }

    if (includeOverwrite) {
      payload.overwrite = Boolean(form.overwrite)
    }

    return payload
  }

  function applyQuestionToForm(question) {
    form.year = Number(question.year)
    form.questionId = Number(question.questionId)
    form.type = question.type
    form.subject = question.subject
    form.title = question.title || ''
    form.pointIdsText = Array.isArray(question.pointIds) ? question.pointIds.join(', ') : ''
    form.stem = question.stem || ''
    form.analysis = question.analysis || ''
    form.answer = question.answer || 'A'

    if (includeOverwrite) {
      form.overwrite = true
    }

    if (question.type === 'choice') {
      replaceOptions(question.options || [], 4)
      subQuestionText.value = ''
    } else {
      replaceOptions(createDefaultOptions(), 4)
      subQuestionText.value = Array.isArray(question.subQuestions)
        ? question.subQuestions.map((item) => item.stem).filter(Boolean).join('\n')
        : ''
    }

    ensureAnswerStillValid()
  }

  return {
    form,
    options,
    subQuestionText,
    pointIds,
    pointSuggestions,
    subQuestions,
    choiceOptions,
    availableAnswerKeys,
    isChoice,
    ensureAnswerStillValid,
    replaceOptions,
    buildPayload,
    applyQuestionToForm,
    questionTypeLabel,
    subjectLabel
  }
}
