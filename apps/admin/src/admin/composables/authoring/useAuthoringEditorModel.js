import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { applyMarkdownToolbarAction } from '../../utils/markdownToolbar'

export function useAuthoringEditorModel({ draftModel, mediaModel }) {
  const focusSection = ref('')
  const pointPickerOpen = ref(false)
  const stemTextareaElement = ref(null)
  const analysisTextareaElement = ref(null)
  const optionTextareaRefs = ref({})

  const isFocusMode = computed(() => focusSection.value === 'stem' || focusSection.value === 'analysis')

  const markdownActions = [
    { key: 'bold', label: '粗体', paths: ['M7 5h6a4 4 0 0 1 0 8H7z', 'M7 13h7a4 4 0 0 1 0 8H7z'] },
    { key: 'italic', label: '斜体', paths: ['M19 4h-5', 'M10 20H5', 'M14 4L10 20'] },
    { key: 'inlineCode', label: '行内代码', paths: ['M16 18l6-6-6-6', 'M8 6l-6 6 6 6', 'M14 4l-4 16'] },
    { key: 'codeBlock', label: '代码块', paths: ['M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z', 'M10 10l-2 2 2 2', 'M14 10l2 2-2 2'] },
    { key: 'formula', label: '公式', paths: ['M18 6H7l6 6-6 6h11', 'M9 12h7'] },
    { key: 'bulletList', label: '无序列表', paths: ['M9 6h11', 'M9 12h11', 'M9 18h11', 'M5 6h.01', 'M5 12h.01', 'M5 18h.01'] },
    { key: 'orderedList', label: '有序列表', paths: ['M10 6h11', 'M10 12h11', 'M10 18h11', 'M4 7h2v4', 'M4 11h4', 'M4 14h4l-4 4h4'] }
  ]
  const imageActionPaths = ['M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z', 'M8.5 10.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z', 'M21 15l-4.6-4.6a1 1 0 0 0-1.4 0L8 15.4 6.6 14a1 1 0 0 0-1.4 0L3 16.2']

  function isBlankField(value) {
    return String(value ?? '').trim().length === 0
  }

  function bindStemTextareaRef(element) {
    stemTextareaElement.value = element
    mediaModel.setStemTextareaRef(element)
  }

  function bindAnalysisTextareaRef(element) {
    analysisTextareaElement.value = element
    mediaModel.setAnalysisTextareaRef(element)
  }

  function setOptionTextareaRef(optionKey, element) {
    const nextElement = element || null
    if (optionTextareaRefs.value[optionKey] === nextElement) {
      return
    }
    optionTextareaRefs.value = {
      ...optionTextareaRefs.value,
      [optionKey]: nextElement
    }
  }

  function focusTextarea(textarea, selectionStart, selectionEnd, rememberSelection) {
    nextTick(() => {
      if (!textarea) return
      textarea.focus()
      textarea.setSelectionRange(selectionStart, selectionEnd)
      rememberSelection?.({ target: textarea })
    })
  }

  function applyToolbarToBody(field, action) {
    const textarea = field === 'stem' ? stemTextareaElement.value : analysisTextareaElement.value
    const currentValue = field === 'stem' ? draftModel.form.stem : draftModel.form.analysis
    const selection = {
      start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(currentValue || '').length,
      end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(currentValue || '').length
    }
    const result = applyMarkdownToolbarAction(currentValue, selection, action)

    if (field === 'stem') {
      draftModel.form.stem = result.value
      focusTextarea(textarea, result.selectionStart, result.selectionEnd, mediaModel.rememberStemSelection)
      return
    }

    draftModel.form.analysis = result.value
    focusTextarea(textarea, result.selectionStart, result.selectionEnd, mediaModel.rememberAnalysisSelection)
  }

  function applyToolbarToOption(option, action) {
    const textarea = optionTextareaRefs.value[option.key]
    const selection = {
      start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(option.text || '').length,
      end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(option.text || '').length
    }
    const result = applyMarkdownToolbarAction(option.text, selection, action)
    option.text = result.value
    draftModel.ensureAnswerStillValid()
    focusTextarea(textarea, result.selectionStart, result.selectionEnd)
  }

  function openBodyImagePicker(field) {
    if (field === 'analysis') {
      mediaModel.rememberAnalysisSelection({ target: analysisTextareaElement.value })
    } else {
      mediaModel.rememberStemSelection({ target: stemTextareaElement.value })
    }
    mediaModel.openStemImagePicker()
  }

  function openOptionImage(option) {
    mediaModel.openOptionImagePicker(option, optionTextareaRefs.value[option.key])
  }

  function handlePointPickerBlur() {
    window.setTimeout(() => {
      pointPickerOpen.value = false
    }, 120)
  }

  function isSectionFocused(section) {
    return focusSection.value === section
  }

  function clearFocusSection() {
    focusSection.value = ''
  }

  function toggleFocusSection(section) {
    focusSection.value = focusSection.value === section ? '' : section
  }

  function handleGlobalKeydown(event) {
    if (event.key === 'Escape' && isFocusMode.value) {
      clearFocusSection()
    }
  }

  onMounted(() => {
    window.addEventListener('keydown', handleGlobalKeydown)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleGlobalKeydown)
  })

  return reactive({
    focusSection,
    pointPickerOpen,
    isFocusMode,
    markdownActions,
    imageActionPaths,
    isBlankField,
    bindStemTextareaRef,
    bindAnalysisTextareaRef,
    setOptionTextareaRef,
    applyToolbarToBody,
    applyToolbarToOption,
    openBodyImagePicker,
    openOptionImage,
    handlePointPickerBlur,
    isSectionFocused,
    clearFocusSection,
    toggleFocusSection
  })
}
