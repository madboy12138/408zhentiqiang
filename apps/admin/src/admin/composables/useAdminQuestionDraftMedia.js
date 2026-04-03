import { nextTick, ref } from 'vue'

export function useAdminQuestionDraftMedia({ form, uploadImage, onAuthExpired, clearFeedback, setMessage }) {
  const uploadingImage = ref(false)
  const stemTextareaRef = ref(null)
  const analysisTextareaRef = ref(null)
  const stemImageInputRef = ref(null)
  const stemSelection = ref({ start: 0, end: 0 })
  const analysisSelection = ref({ start: 0, end: 0 })
  const optionImageTarget = ref(null)
  // 上传按钮共用一套入口，因此需要记住最近一次激活的是题干还是解析输入框。
  const activeBodyField = ref('stem')

  function setStemTextareaRef(element) {
    stemTextareaRef.value = element
  }

  function setAnalysisTextareaRef(element) {
    analysisTextareaRef.value = element
  }

  function setStemImageInputRef(element) {
    stemImageInputRef.value = element
  }

  function getClipboardImageFile(event) {
    const items = Array.from(event?.clipboardData?.items || [])
    for (const item of items) {
      if (!String(item?.type || '').toLowerCase().startsWith('image/')) continue
      const file = item.getAsFile?.()
      if (file) return file
    }
    return null
  }

  function buildMarkdownInsertion(value, selection, markdown) {
    const snippet = String(markdown || '').trim()
    if (!snippet) return null

    const source = String(value || '')
    const fallbackPosition = source.length
    const start = Number.isInteger(selection?.start)
      ? Math.max(0, Math.min(selection.start, source.length))
      : fallbackPosition
    const end = Number.isInteger(selection?.end) ? Math.max(start, Math.min(selection.end, source.length)) : start
    const before = source.slice(0, start)
    const after = source.slice(end)
    const prefix = before && !before.endsWith('\n') ? '\n\n' : ''
    const suffix = after && !after.startsWith('\n') ? '\n\n' : ''
    const insertion = `${prefix}${snippet}${suffix}`
    const caret = before.length + insertion.length

    return {
      value: `${before}${insertion}${after}`,
      caret
    }
  }

  function focusTextareaAtCaret(textarea, caret) {
    nextTick(() => {
      if (!textarea) return
      textarea.focus()
      textarea.setSelectionRange(caret, caret)
    })
  }

  function rememberStemSelection(event) {
    const target = event?.target || stemTextareaRef.value
    if (!target) return
    activeBodyField.value = 'stem'
    stemSelection.value = {
      start: Number.isInteger(target.selectionStart) ? target.selectionStart : String(form.stem || '').length,
      end: Number.isInteger(target.selectionEnd) ? target.selectionEnd : String(form.stem || '').length
    }
  }

  function rememberAnalysisSelection(event) {
    const target = event?.target || analysisTextareaRef.value
    if (!target) return
    activeBodyField.value = 'analysis'
    analysisSelection.value = {
      start: Number.isInteger(target.selectionStart) ? target.selectionStart : String(form.analysis || '').length,
      end: Number.isInteger(target.selectionEnd) ? target.selectionEnd : String(form.analysis || '').length
    }
  }

  function insertMarkdownIntoStem(selection, markdown, textarea) {
    // 上传接口返回 markdown 片段，插入时尽量保住用户当前的光标语义和段落边界。
    const result = buildMarkdownInsertion(form.stem, selection || stemSelection.value, markdown)
    if (!result) return

    form.stem = result.value
    stemSelection.value = { start: result.caret, end: result.caret }
    focusTextareaAtCaret(textarea || stemTextareaRef.value, result.caret)
  }

  function insertMarkdownIntoAnalysis(selection, markdown, textarea) {
    const result = buildMarkdownInsertion(form.analysis, selection || analysisSelection.value, markdown)
    if (!result) return

    form.analysis = result.value
    analysisSelection.value = { start: result.caret, end: result.caret }
    focusTextareaAtCaret(textarea || analysisTextareaRef.value, result.caret)
  }

  function insertMarkdownIntoOption(option, selection, markdown, textarea) {
    const result = buildMarkdownInsertion(option?.text, selection, markdown)
    if (!result) return

    option.text = result.value
    focusTextareaAtCaret(textarea, result.caret)
  }

  function openStemImagePicker() {
    if (uploadingImage.value) return
    optionImageTarget.value = null
    stemImageInputRef.value?.click()
  }

  function openOptionImagePicker(option, textarea) {
    if (uploadingImage.value) return

    optionImageTarget.value = {
      option,
      textarea,
      selection: {
        start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(option?.text || '').length,
        end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(option?.text || '').length
      }
    }
    stemImageInputRef.value?.click()
  }

  async function uploadQuestionImageAndInsert({ file, onSuccess }) {
    clearFeedback?.()
    uploadingImage.value = true

    try {
      const response = await uploadImage?.(file)

      onSuccess(response.markdown)
      setMessage?.('success', response.message || '图片已上传并插入当前输入框')
    } catch (error) {
      // 鉴权失败和普通上传失败要区别处理；前者需要立刻把管理台切回登录态。
      if (error?.status === 401 || error?.status === 403) {
        onAuthExpired?.()
        setMessage?.('error', error?.message || '登录已过期，请重新进入管理台')
        return
      }
      setMessage?.('error', error?.message || '图片上传失败，请稍后重试')
    } finally {
      uploadingImage.value = false
    }
  }

  async function handleStemImageSelected(event) {
    const input = event?.target
    const file = input?.files?.[0]
    if (!file) return
    const pendingOptionTarget = optionImageTarget.value

    await uploadQuestionImageAndInsert({
      file,
      onSuccess(markdown) {
        if (pendingOptionTarget?.option) {
          insertMarkdownIntoOption(pendingOptionTarget.option, pendingOptionTarget.selection, markdown, pendingOptionTarget.textarea)
          return
        }
        // 工具栏入口跟随最近一次激活的正文区域，避免用户切到解析后仍插回题干。
        if (activeBodyField.value === 'analysis') {
          insertMarkdownIntoAnalysis(analysisSelection.value, markdown, analysisTextareaRef.value)
          return
        }
        insertMarkdownIntoStem(stemSelection.value, markdown, stemTextareaRef.value)
      }
    })
    optionImageTarget.value = null

    if (input) {
      input.value = ''
    }
  }

  async function handleStemPaste(event) {
    const imageFile = getClipboardImageFile(event)
    if (!imageFile || uploadingImage.value) return

    event.preventDefault()
    const textarea = event?.target
    const selection = {
      start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(form.stem || '').length,
      end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(form.stem || '').length
    }

    rememberStemSelection(event)
    await uploadQuestionImageAndInsert({
      file: imageFile,
      onSuccess(markdown) {
        insertMarkdownIntoStem(selection, markdown, textarea)
      }
    })
  }

  async function handleAnalysisPaste(event) {
    const imageFile = getClipboardImageFile(event)
    if (!imageFile || uploadingImage.value) return

    event.preventDefault()
    const textarea = event?.target
    const selection = {
      start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(form.analysis || '').length,
      end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(form.analysis || '').length
    }

    rememberAnalysisSelection(event)
    await uploadQuestionImageAndInsert({
      file: imageFile,
      onSuccess(markdown) {
        insertMarkdownIntoAnalysis(selection, markdown, textarea)
      }
    })
  }

  async function handleOptionPaste(option, event) {
    const imageFile = getClipboardImageFile(event)
    if (!imageFile || uploadingImage.value) return

    event.preventDefault()
    const textarea = event?.target
    const selection = {
      start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(option?.text || '').length,
      end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(option?.text || '').length
    }

    await uploadQuestionImageAndInsert({
      file: imageFile,
      onSuccess(markdown) {
        insertMarkdownIntoOption(option, selection, markdown, textarea)
      }
    })
  }

  return {
    uploadingImage,
    stemTextareaRef,
    analysisTextareaRef,
    stemImageInputRef,
    setStemTextareaRef,
    setAnalysisTextareaRef,
    setStemImageInputRef,
    rememberStemSelection,
    rememberAnalysisSelection,
    openStemImagePicker,
    openOptionImagePicker,
    handleStemImageSelected,
    handleStemPaste,
    handleAnalysisPaste,
    handleOptionPaste
  }
}
