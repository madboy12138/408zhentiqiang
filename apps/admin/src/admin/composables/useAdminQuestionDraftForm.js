import { computed, reactive, ref } from 'vue'
import { getOrderedPointEntriesBySubject, getSyllabusPointName } from '../../data/questionBank/syllabus'
import {
  createEmptyGradingRubric,
  createEmptyGradingRubricDraft,
  normalizeGradingRubric,
  normalizeGradingRubricDraft
} from '../utils/gradingRubric'

export const subjectNameMap = { ds: '数据结构', co: '组成原理', os: '操作系统', cn: '计算机网络' }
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

export function createDefaultDraftForm({ includeOverwrite = false, initialYear } = {}) {
  // 草稿结构同时服务“新建题目”和“继续编辑”，因此默认字段保持最小但稳定。
  const base = {
    questionUid: '',
    year: Number(initialYear) || getDefaultYear(),
    questionId: 1,
    type: 'choice',
    subject: 'ds',
    title: '',
    pointIdsText: '',
    stem: '',
    analysis: '',
    answer: 'A',
    gradingRubric: createEmptyGradingRubric(),
    gradingRubricDraft: createEmptyGradingRubricDraft()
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
  const pointSearchQuery = ref('')

  // 知识点输入允许中英文逗号、分号和空白混输，统一在这里归一成后端需要的数组。
  const pointIds = computed(() =>
    String(form.pointIdsText || '')
      .split(/[\s,，;；]+/)
      .map((item) => item.trim())
      .filter(Boolean)
  )

  const pointSuggestions = computed(() => getOrderedPointEntriesBySubject(subjectNameMap[form.subject] || ''))
  const selectedPointEntries = computed(() =>
    pointIds.value.map((pointId) => {
      const matchedPoint = pointSuggestions.value.find((item) => item.id === pointId)
      if (matchedPoint) return matchedPoint

      return {
        id: pointId,
        name: getSyllabusPointName(pointId),
        displayLabel: getSyllabusPointName(pointId)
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

  // 主观题子问仍以多行文本编辑，只有在预览和提交前才转换成结构化列表。
  const subQuestions = computed(() =>
    normalizeSubQuestionItems(
      subQuestionText.value
        .split('\n')
        .map((line, index) => ({ id: index + 1, stem: line.trim() }))
    )
  )

  // 占位选项会保留在界面上，但不会随着提交一起写入后端。
  const choiceOptions = computed(() =>
    options
      .map((item) => ({ key: item.key, text: item.text }))
      .filter((item) => item.key.trim() && item.text.trim())
  )

  const availableAnswerKeys = computed(() => choiceOptions.value.filter((item) => item.text.trim()).map((item) => item.key))
  const isChoice = computed(() => form.type === 'choice')

  function ensureAnswerStillValid() {
    // 删除或清空选项后，答案键必须同步回收到当前仍然存在的候选项里。
    if (!availableAnswerKeys.value.includes(form.answer)) {
      form.answer = availableAnswerKeys.value[0] || 'A'
    }
  }

  function replaceOptions(nextOptions, minimumCount = 4) {
    const sourceItems = Array.isArray(nextOptions) ? nextOptions : []
    // 编辑已有题目时既要保留真实选项数，也要维持界面的最小输入位和最大上限。
    const count = Math.max(Math.min(Math.max(sourceItems.length, minimumCount), MAX_CHOICE_OPTIONS), 2)
    const next = optionAlphabet.slice(0, count).map((key, index) => ({
      key,
      text: String(sourceItems[index]?.text || '')
    }))

    options.splice(0, options.length, ...next)
    ensureAnswerStillValid()
  }

  function buildPayload() {
    // 所有提交都统一从这里组装请求体，避免视图层散落题型分支判断。
    const payload = {
      questionUid: String(form.questionUid || '').trim(),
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
      subQuestions: isChoice.value ? [] : subQuestions.value,
      gradingRubric: isChoice.value ? {} : normalizeGradingRubric(form.gradingRubric),
      gradingRubricDraft: isChoice.value ? {} : normalizeGradingRubricDraft(form.gradingRubricDraft)
    }

    if (includeOverwrite) {
      payload.overwrite = Boolean(form.overwrite)
    }

    return payload
  }

  function applyQuestionToForm(question) {
    // 回填入口统一处理“读取已有题目”和“发布后重新编辑”，保证草稿形态一致。
    form.year = Number(question.year)
    form.questionId = Number(question.questionId)
    form.questionUid = String(question.questionUid || '')
    form.type = question.type
    form.subject = question.subject
    form.title = question.title || ''
    form.pointIdsText = Array.isArray(question.pointIds) ? question.pointIds.join(', ') : ''
    form.stem = question.stem || ''
    form.analysis = question.analysis || ''
    form.answer = question.answer || 'A'
    form.gradingRubric = normalizeGradingRubric(question.gradingRubric)
    form.gradingRubricDraft = normalizeGradingRubricDraft(question.gradingRubricDraft)

    if (includeOverwrite) {
      form.overwrite = true
    }

    if (question.type === 'choice') {
      replaceOptions(question.options || [], 4)
      subQuestionText.value = ''
      form.gradingRubric = createEmptyGradingRubric()
      form.gradingRubricDraft = createEmptyGradingRubricDraft()
    } else {
      replaceOptions(createDefaultOptions(), 4)
      subQuestionText.value = subQuestionItemsToText(question.subQuestions)
    }

    ensureAnswerStillValid()
  }

  function setSubQuestionsFromItems(items) {
    subQuestionText.value = subQuestionItemsToText(items)
  }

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
    ensureAnswerStillValid,
    replaceOptions,
    buildPayload,
    applyQuestionToForm,
    setSubQuestionsFromItems,
    questionTypeLabel,
    subjectLabel
  }
}
