<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { getOrderedPointEntriesBySubject } from '../data/questionBank/syllabus'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import {
  loadExistingQuestionDraft,
  previewQuestionDraft,
  publishQuestionDraft,
  saveQuestionMarkdown,
  uploadQuestionImage
} from './services/adminAuthoringApi'
import { buildLocalPreviewResponse } from './utils/authoringPreview'
import { emitQuestionBankUpdate } from '../utils/questionBankSync'

const props = defineProps({
  accessToken: {
    type: String,
    default: ''
  },
  adminUser: {
    type: Object,
    default: () => null
  }
})

const emit = defineEmits(['logout', 'auth-expired'])

const subjectNameMap = { ds: '数据结构', co: '组成原理', os: '操作系统', cn: '计算机网络' }
const optionAlphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const MAX_CHOICE_OPTIONS = 6

function getDefaultYear() {
  return new Date().getFullYear()
}

function createDefaultOptions(count = 4) {
  return optionAlphabet.slice(0, count).map((key) => ({ key, text: '' }))
}

function createDefaultForm() {
  return {
    year: getDefaultYear(),
    questionId: 1,
    type: 'choice',
    subject: 'ds',
    title: '',
    pointIdsText: '',
    stem: '',
    analysis: '',
    answer: 'A',
    overwrite: true
  }
}

const form = reactive(createDefaultForm())
const loadForm = reactive({ year: form.year, questionId: form.questionId })
const options = reactive(createDefaultOptions())
const subQuestionText = ref('')
const loadingAction = ref('')
const loadingExisting = ref(false)
const errorText = ref('')
const successText = ref('')
const copySuccess = ref('')
const preview = ref(null)
const lastPreviewSignature = ref('')
const uploadingImage = ref(false)
const stemTextareaRef = ref(null)
const analysisTextareaRef = ref(null)
const stemImageInputRef = ref(null)
const stemSelection = ref({ start: 0, end: 0 })
const analysisSelection = ref({ start: 0, end: 0 })
const activeBodyField = ref('stem')

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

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
const previewQuestion = computed(() => preview.value?.question || null)
const markdownOutput = computed(() => preview.value?.markdown || '')
const targetPath = computed(() => preview.value?.targetPath || '')
const savedPath = computed(() => preview.value?.savedPath || '')
const sourceSummary = computed(() => preview.value?.sourceSummary || null)
const currentPayloadSignature = computed(() => JSON.stringify(buildPayload()))
const previewDirty = computed(
  () => Boolean(preview.value) && Boolean(lastPreviewSignature.value) && lastPreviewSignature.value !== currentPayloadSignature.value
)
const previewModeLabel = computed(() => {
  if (!preview.value) return '未生成'
  return preview.value.previewMode === 'local' ? '本地兜底预览' : '后端校验预览'
})
const readinessChecklist = computed(() => [
  {
    label: '基础元数据',
    ok: Number(form.year) > 0 && Number(form.questionId) > 0 && Boolean(form.title.trim()),
    detail: `${form.year || '-'} / ${form.questionId || '-'} / ${form.title.trim() ? '标题已填' : '缺少标题'}`
  },
  {
    label: '知识点',
    ok: pointIds.value.length > 0,
    detail: pointIds.value.length ? `${pointIds.value.length} 个 pointIds` : '至少填写 1 个知识点'
  },
  {
    label: '题干',
    ok: Boolean(form.stem.trim()),
    detail: form.stem.trim() ? `${form.stem.trim().length} 字内容` : '题干不能为空'
  },
  isChoice.value
    ? {
        label: '选项与答案',
        ok: choiceOptions.value.length >= 2 && availableAnswerKeys.value.includes(form.answer),
        detail:
          choiceOptions.value.length >= 2
            ? `${choiceOptions.value.length} 个选项，答案 ${form.answer || '-'}`
            : '至少保留 2 个有效选项'
      }
    : {
        label: '主观题结构',
        ok: subQuestions.value.length > 0 || Boolean(form.analysis.trim()),
        detail: subQuestions.value.length ? `${subQuestions.value.length} 条小问` : '建议补充小问或解析'
      },
  {
    label: '解析',
    ok: Boolean(form.analysis.trim()),
    detail: form.analysis.trim() ? `${form.analysis.trim().length} 字解析` : '解析为空，但允许保存'
  }
])
const heroMetrics = computed(() => [
  { label: '工作流', value: '读取 -> 校验 -> 写库 -> 发布' },
  { label: '当前题型', value: isChoice.value ? '选择题' : '主观题' },
  { label: '准备度', value: `${readinessChecklist.value.filter((item) => item.ok).length}/${readinessChecklist.value.length}` }
])
const operationFacts = computed(() => [
  { label: '预览模式', value: previewModeLabel.value, tone: preview.value?.previewMode === 'local' ? 'warn' : 'info' },
  { label: '输出目标', value: targetPath.value || '尚未生成', tone: targetPath.value ? 'success' : 'neutral' },
  {
    label: '同步状态',
    value: sourceSummary.value ? formatSyncStatus(sourceSummary.value.syncStatus) : preview.value?.publishAction || '待发布',
    tone: sourceSummary.value ? syncStatusTone(sourceSummary.value.syncStatus) : preview.value?.publishAction ? 'success' : 'neutral'
  }
])

function clearFeedback() {
  errorText.value = ''
  successText.value = ''
  copySuccess.value = ''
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

function isMissingAdminRoute(error) {
  return error?.status === 404 || /not found/i.test(String(error?.message || ''))
}

function syncStatusTone(status) {
  if (status === 'synced') return 'success'
  if (status === 'mismatch') return 'warn'
  return 'info'
}

function formatSyncStatus(status) {
  if (status === 'synced') return 'Markdown / 数据库已对齐'
  if (status === 'mismatch') return 'Markdown 与数据库内容不一致'
  if (status === 'markdown-only') return '仅发现 Markdown'
  if (status === 'database-only') return '仅数据库存在'
  return '待检查'
}

function formatLoadedFrom(loadedFrom) {
  if (loadedFrom === 'markdown') return '优先读取 Markdown 源文件'
  if (loadedFrom === 'database') return '从数据库回填'
  return '草稿编辑'
}

function replaceOptions(nextOptions, minimumCount = 4) {
  const sourceItems = Array.isArray(nextOptions) ? nextOptions : []
  const count = Math.max(Math.min(Math.max(sourceItems.length, minimumCount), MAX_CHOICE_OPTIONS), 2)
  const next = optionAlphabet.slice(0, count).map((key, index) => ({ key, text: String(sourceItems[index]?.text || '') }))
  options.splice(0, options.length, ...next)
  ensureAnswerStillValid()
}

function syncLoaderWithCurrentForm() {
  loadForm.year = Number(form.year) || getDefaultYear()
  loadForm.questionId = Number(form.questionId) || 1
}

function ensureAnswerStillValid() {
  if (!availableAnswerKeys.value.includes(form.answer)) {
    form.answer = availableAnswerKeys.value[0] || 'A'
  }
}

function buildPayload() {
  return {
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
    overwrite: Boolean(form.overwrite)
  }
}

function markPreviewFresh() {
  lastPreviewSignature.value = currentPayloadSignature.value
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
  form.overwrite = true
  if (question.type === 'choice') {
    replaceOptions(question.options || [], 4)
    subQuestionText.value = ''
  } else {
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = Array.isArray(question.subQuestions) ? question.subQuestions.map((item) => item.stem).filter(Boolean).join('\n') : ''
  }
  syncLoaderWithCurrentForm()
  ensureAnswerStillValid()
}

function resetForm() {
  Object.assign(form, createDefaultForm())
  replaceOptions(createDefaultOptions(), 4)
  subQuestionText.value = ''
  preview.value = null
  lastPreviewSignature.value = ''
  syncLoaderWithCurrentForm()
  clearFeedback()
}

function fillChoiceSample() {
  form.year = 2026
  form.questionId = 99
  form.type = 'choice'
  form.subject = 'ds'
  form.title = '示例：复杂度判断'
  form.pointIdsText = 'DS-1-1'
  form.answer = 'C'
  form.stem = '以下伪代码的时间复杂度是（ ）。\n\n```c\nfor (int i = 1; i < n; i <<= 1) {\n  for (int j = 0; j < n; j++) {\n    sum += j;\n  }\n}\n```'
  form.analysis = '外层循环每次乘 2，因此执行次数为 $O(\\log n)$；内层循环每次执行 $n$ 次，总复杂度为 $O(n\\log n)$。'
  subQuestionText.value = ''
  replaceOptions([{ text: '$O(\\log n)$' }, { text: '$O(n)$' }, { text: '$O(n\\log n)$' }, { text: '$O(n^2)$' }], 4)
  syncLoaderWithCurrentForm()
}

function fillSubjectiveSample() {
  form.year = 2026
  form.questionId = 88
  form.type = 'subjective'
  form.subject = 'os'
  form.title = '示例：银行家算法分析'
  form.pointIdsText = 'OS-2-5'
  form.answer = 'A'
  form.stem = '某系统有 3 类资源，给定当前分配矩阵和最大需求矩阵，请判断系统是否安全，并给出一条安全序列。'
  form.analysis = '先计算 Need 矩阵，再从 Available 开始迭代寻找可满足的进程。若存在完整安全序列，则系统安全。'
  subQuestionText.value = '写出 Need 矩阵\n判断当前状态是否安全\n给出一条安全序列'
  replaceOptions(createDefaultOptions(), 4)
  syncLoaderWithCurrentForm()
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

function buildMarkdownInsertion(value, selection, markdown) {
  const snippet = String(markdown || '').trim()
  if (!snippet) return null

  const source = String(value || '')
  const fallbackPosition = source.length
  const start = Number.isInteger(selection?.start)
    ? Math.max(0, Math.min(selection.start, source.length))
    : fallbackPosition
  const end = Number.isInteger(selection?.end)
    ? Math.max(start, Math.min(selection.end, source.length))
    : start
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

function insertMarkdownIntoStem(markdown) {
  const result = buildMarkdownInsertion(form.stem, stemSelection.value, markdown)
  if (!result) return

  form.stem = result.value
  stemSelection.value = { start: result.caret, end: result.caret }
  focusTextareaAtCaret(stemTextareaRef.value, result.caret)
}

function insertMarkdownIntoAnalysis(markdown) {
  const result = buildMarkdownInsertion(form.analysis, analysisSelection.value, markdown)
  if (!result) return

  form.analysis = result.value
  analysisSelection.value = { start: result.caret, end: result.caret }
  focusTextareaAtCaret(analysisTextareaRef.value, result.caret)
}

function insertMarkdownIntoOption(option, selection, markdown, textarea) {
  const result = buildMarkdownInsertion(option?.text, selection, markdown)
  if (!result) return

  option.text = result.value
  focusTextareaAtCaret(textarea, result.caret)
}

function openStemImagePicker() {
  if (uploadingImage.value) return
  stemImageInputRef.value?.click()
}

async function uploadQuestionImageAndInsert({ file, onSuccess }) {
  clearFeedback()
  uploadingImage.value = true

  try {
    const response = await uploadQuestionImage(
      {
        year: Number(form.year),
        questionId: Number(form.questionId),
        file
      },
      props.accessToken
    )
    onSuccess(response.markdown)
    setMessage('success', response.message || '图片已上传并插入当前输入框')
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    setMessage('error', error?.message || '图片上传失败，请稍后重试')
  } finally {
    uploadingImage.value = false
  }
}

async function handleStemImageSelected(event) {
  const input = event?.target
  const file = input?.files?.[0]
  if (!file) return

  await uploadQuestionImageAndInsert({
    file,
    onSuccess(markdown) {
      if (activeBodyField.value === 'analysis') {
        insertMarkdownIntoAnalysis(markdown)
        return
      }
      insertMarkdownIntoStem(markdown)
    }
  })

  if (input) {
    input.value = ''
  }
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

async function handleStemPaste(event) {
  const imageFile = getClipboardImageFile(event)
  if (!imageFile || uploadingImage.value) return

  event.preventDefault()
  rememberStemSelection(event)
  await uploadQuestionImageAndInsert({
    file: imageFile,
    onSuccess(markdown) {
      insertMarkdownIntoStem(markdown)
    }
  })
}

async function handleAnalysisPaste(event) {
  const imageFile = getClipboardImageFile(event)
  if (!imageFile || uploadingImage.value) return

  event.preventDefault()
  rememberAnalysisSelection(event)
  await uploadQuestionImageAndInsert({
    file: imageFile,
    onSuccess(markdown) {
      insertMarkdownIntoAnalysis(markdown)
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

function togglePoint(pointId) {
  const nextSet = new Set(pointIds.value)
  if (nextSet.has(pointId)) nextSet.delete(pointId)
  else nextSet.add(pointId)
  form.pointIdsText = Array.from(nextSet).join(', ')
}

async function loadExisting() {
  clearFeedback()
  loadingExisting.value = true
  try {
    const response = await loadExistingQuestionDraft(
      { year: Number(loadForm.year), questionId: Number(loadForm.questionId) },
      props.accessToken
    )
    applyQuestionToForm(response.question)
    preview.value = response
    markPreviewFresh()
    setMessage('success', response.message || '题目已读取到编辑器')
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    setMessage('error', error?.message || '读取题目失败，请稍后重试')
  } finally {
    loadingExisting.value = false
  }
}

async function runAction(action) {
  clearFeedback()
  loadingAction.value = action
  try {
    const payload = buildPayload()
    const response =
      action === 'preview'
        ? await previewQuestionDraft(payload, props.accessToken)
        : action === 'save'
          ? await saveQuestionMarkdown(payload, props.accessToken)
          : await publishQuestionDraft(payload, props.accessToken)
    preview.value = response
    markPreviewFresh()
    if (action === 'publish') {
      emitQuestionBankUpdate({
        affectedYears: [Number(response?.question?.year || payload.year)],
        questionUid: response?.question?.questionUid || '',
        reason: 'admin-authoring-publish'
      })
    }
    setMessage('success', response.message || '操作成功')
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    if (action === 'preview' && isMissingAdminRoute(error)) {
      try {
        const localPreview = buildLocalPreviewResponse(buildPayload())
        preview.value = localPreview
        markPreviewFresh()
        setMessage('success', localPreview.message)
        return
      } catch (localError) {
        preview.value = null
        lastPreviewSignature.value = ''
        setMessage('error', localError?.message || '本地预览生成失败，请检查题目内容')
        return
      }
    }
    if (action !== 'preview' && isMissingAdminRoute(error)) {
      setMessage('error', '当前后端还没加载后台录题接口，请重启 backend 服务后再执行写入或发布。')
      return
    }
    setMessage('error', error?.message || '录题操作失败，请稍后重试')
  } finally {
    loadingAction.value = ''
  }
}

async function copyMarkdown() {
  if (!markdownOutput.value) return
  try {
    await navigator.clipboard.writeText(markdownOutput.value)
    copySuccess.value = 'Markdown 已复制到剪贴板'
  } catch {
    copySuccess.value = '当前环境不支持自动复制'
  }
}

onMounted(async () => {
  fillChoiceSample()
  await ensureMarkdownRuntime()
  ensureAnswerStillValid()
})
</script>

<template>
  <div class="page">
    <header class="panel topbar">
      <div>
        <h1 class="brand">
          <span class="decor">&lt;</span><span class="brand-number">408</span><span>录题工作台</span><span class="decor">/&gt;</span><span class="caret"></span>
        </h1>
        <p class="muted">固定地址直达的后台 demo，先把“读取现有题目、校验预览、写库、发布”做顺手。</p>
      </div>
      <div class="pill-row">
        <span class="pill">入口 <code>/admin/</code></span>
        <span class="pill">角色 {{ props.adminUser?.role || 'admin' }}</span>
        <button type="button" class="ghost-btn logout-btn" @click="emit('logout')">退出后台</button>
      </div>
    </header>

    <section class="panel hero">
      <div>
        <p class="kicker">Authoring Flow</p>
        <h2>基于现有录题逻辑的后台工作台</h2>
        <p class="muted">后台继续复用 Markdown 结构、导题校验和数据库发布链路，不会再形成“脚本一套、后台一套”的双轨标准。</p>
      </div>
      <div class="metric-grid">
        <article v-for="metric in heroMetrics" :key="metric.label" class="metric">
          <span>{{ metric.label }}</span>
          <strong>{{ metric.value }}</strong>
        </article>
      </div>
    </section>

    <main class="workspace">
      <div class="left-column">
        <section class="utility-grid">
          <article class="panel card">
            <div class="row between">
              <div>
                <p class="kicker">Load Existing</p>
                <h2>读取已有题目</h2>
              </div>
              <button type="button" class="ghost-btn" @click="syncLoaderWithCurrentForm">使用当前编号</button>
            </div>
            <p class="muted small">优先从 Markdown 源文件读取；如果文件不存在，再从数据库回填。</p>
            <div class="grid2">
              <label><span>年份</span><input v-model.number="loadForm.year" type="number" min="2000" max="2100" /></label>
              <label><span>题号</span><input v-model.number="loadForm.questionId" type="number" min="1" /></label>
            </div>
            <div class="row wrap">
              <button type="button" class="ghost-btn strong" :disabled="loadingExisting" @click="loadExisting">
                {{ loadingExisting ? '读取中...' : '读取已有题目' }}
              </button>
              <button type="button" class="ghost-btn" @click="resetForm">清空重置</button>
            </div>
            <div class="fact-grid">
              <div class="fact"><span>当前来源</span><strong>{{ sourceSummary ? formatLoadedFrom(sourceSummary.loadedFrom) : '尚未读取现有题目' }}</strong></div>
              <div class="fact"><span>同步状态</span><strong>{{ sourceSummary ? formatSyncStatus(sourceSummary.syncStatus) : '待检查' }}</strong></div>
            </div>
          </article>

          <article class="panel card">
            <div class="row between">
              <div>
                <p class="kicker">Readiness</p>
                <h2>录题检查</h2>
              </div>
              <span class="pill">{{ readinessChecklist.filter((item) => item.ok).length }}/{{ readinessChecklist.length }}</span>
            </div>
            <ul class="check-list">
              <li v-for="item in readinessChecklist" :key="item.label" class="check-item" :class="{ ok: item.ok, pending: !item.ok }">
                <span class="dot">{{ item.ok ? '✓' : '·' }}</span>
                <div><strong>{{ item.label }}</strong><small>{{ item.detail }}</small></div>
              </li>
            </ul>
          </article>
        </section>

        <section class="panel card">
          <div class="row between">
            <div>
              <p class="kicker">Editor</p>
              <h2>题目录入</h2>
              <p class="muted small">左侧维护元数据、题干与答案结构，右侧同步查看导出结果。</p>
            </div>
            <div class="row wrap">
              <button type="button" class="ghost-btn" @click="fillChoiceSample">载入选择题样例</button>
              <button type="button" class="ghost-btn" @click="fillSubjectiveSample">载入主观题样例</button>
            </div>
          </div>

          <section class="section">
            <div class="section-head"><h3>基础信息</h3><span>year / questionId / type / subject</span></div>
            <div class="form-grid">
              <label><span>年份</span><input v-model.number="form.year" type="number" min="2000" max="2100" /></label>
              <label><span>题号</span><input v-model.number="form.questionId" type="number" min="1" /></label>
              <label>
                <span>题型</span>
                <select v-model="form.type">
                  <option value="choice">choice / 选择题</option>
                  <option value="subjective">subjective / 主观题</option>
                </select>
              </label>
              <label>
                <span>学科</span>
                <select v-model="form.subject">
                  <option value="ds">ds / 数据结构</option>
                  <option value="co">co / 组成原理</option>
                  <option value="os">os / 操作系统</option>
                  <option value="cn">cn / 计算机网络</option>
                </select>
              </label>
              <label class="full"><span>标题</span><input v-model="form.title" type="text" placeholder="例如：AOE 网 / 时间复杂度 / 银行家算法" /></label>
              <label class="full">
                <span>知识点 ID</span>
                <textarea v-model="form.pointIdsText" rows="2" placeholder="支持逗号、空格或换行分隔，例如：DS-1-1, DS-5-5"></textarea>
              </label>
            </div>
          </section>

          <section class="section">
            <div class="section-head"><h3>知识点快捷插入</h3><span>点击即可追加或移除 pointIds</span></div>
            <div class="point-grid">
              <button
                v-for="point in pointSuggestions"
                :key="point.id"
                type="button"
                class="point-chip"
                :class="{ active: pointIds.includes(point.id) }"
                @click="togglePoint(point.id)"
              >
                <span>{{ point.id }}</span><small>{{ point.name }}</small>
              </button>
            </div>
          </section>

          <section class="section">
            <div class="section-head">
              <h3>{{ isChoice ? '选项与答案' : '主观题结构' }}</h3>
              <span>{{ isChoice ? '支持动态增减选项' : '每行一条小问，便于拆分评分点' }}</span>
            </div>
            <template v-if="isChoice">
              <div class="row between">
                <label class="answer-select">
                  <span>正确答案</span>
                  <select v-model="form.answer">
                    <option v-for="key in availableAnswerKeys.length ? availableAnswerKeys : ['A']" :key="key" :value="key">{{ key }}</option>
                  </select>
                </label>
                <button type="button" class="ghost-btn" :disabled="options.length >= MAX_CHOICE_OPTIONS" @click="addOption">添加选项</button>
              </div>
              <p class="muted small field-helper">选项输入框也支持直接粘贴图片，会自动上传并插入当前光标位置。</p>
              <div class="option-grid">
                <article v-for="(option, index) in options" :key="option.key" class="option-card">
                  <div class="row between">
                    <strong>选项 {{ option.key }}</strong>
                    <button type="button" class="link-btn" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>
                  </div>
                  <textarea
                    v-model="option.text"
                    rows="4"
                    :placeholder="`请输入选项 ${option.key}，支持 Markdown / 公式 / 代码块`"
                    @input="ensureAnswerStillValid"
                    @paste="handleOptionPaste(option, $event)"
                  ></textarea>
                </article>
              </div>
            </template>
            <label v-else class="full">
              <span>主观题小问（可选，每行一条）</span>
              <textarea v-model="subQuestionText" rows="5" placeholder="例如：&#10;写出 Need 矩阵&#10;判断当前状态是否安全&#10;给出一条安全序列"></textarea>
            </label>
          </section>

          <section class="section">
            <div class="section-head">
              <h3>题目正文</h3>
              <div class="row wrap section-actions">
                <span>题干和解析都支持 Markdown、公式、代码块、图片</span>
                <button
                  type="button"
                  class="ghost-btn"
                  :disabled="uploadingImage || Number(form.year) <= 0 || Number(form.questionId) <= 0"
                  @click="openStemImagePicker"
                >
                  {{ uploadingImage ? '上传中...' : '上传图片' }}
                </button>
              </div>
            </div>
            <input
              ref="stemImageInputRef"
              class="sr-only"
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif"
              @change="handleStemImageSelected"
            />
            <p class="muted small field-helper">
              题干和解析都支持直接粘贴图片；上面的“上传图片”会插入到当前聚焦的正文输入框。文件会保存到
              <code>question-assets/{{ form.year }}/{{ form.questionId }}/</code>。
            </p>
            <label class="full">
              <span>题干</span>
              <textarea
                ref="stemTextareaRef"
                v-model="form.stem"
                rows="10"
                placeholder="支持 Markdown、图片、代码块、公式"
                @focus="rememberStemSelection"
                @click="rememberStemSelection"
                @keyup="rememberStemSelection"
                @paste="handleStemPaste"
                @select="rememberStemSelection"
              ></textarea>
            </label>
            <label class="full">
              <span>解析</span>
              <textarea
                ref="analysisTextareaRef"
                v-model="form.analysis"
                rows="8"
                placeholder="建议写清楚关键步骤、结论和易错点"
                @focus="rememberAnalysisSelection"
                @click="rememberAnalysisSelection"
                @keyup="rememberAnalysisSelection"
                @paste="handleAnalysisPaste"
                @select="rememberAnalysisSelection"
              ></textarea>
            </label>
          </section>

          <div class="toolbar">
            <label class="row"><input v-model="form.overwrite" type="checkbox" /><span>覆盖同路径已有 Markdown 文件</span></label>
            <div class="row wrap">
              <button type="button" class="ghost-btn" :disabled="loadingAction !== ''" @click="runAction('preview')">{{ loadingAction === 'preview' ? '校验中...' : '校验并预览' }}</button>
              <button type="button" class="ghost-btn strong" :disabled="loadingAction !== ''" @click="runAction('save')">{{ loadingAction === 'save' ? '写入中...' : '写入题库目录' }}</button>
              <button type="button" class="primary-btn" :disabled="loadingAction !== ''" @click="runAction('publish')">{{ loadingAction === 'publish' ? '发布中...' : '写入并同步发布' }}</button>
            </div>
          </div>

          <p v-if="errorText" class="feedback error">{{ errorText }}</p>
          <p v-if="successText" class="feedback success">{{ successText }}</p>
        </section>
      </div>

      <section class="panel card preview-card">
        <div class="row between">
          <div>
            <p class="kicker">Preview</p>
            <h2>导出预览</h2>
            <p class="muted small">展示当前题目的渲染效果、来源状态和生成后的 Markdown 文本。</p>
          </div>
          <button type="button" class="ghost-btn" :disabled="!markdownOutput" @click="copyMarkdown">复制 Markdown</button>
        </div>

        <p v-if="copySuccess" class="feedback info">{{ copySuccess }}</p>
        <p v-if="previewDirty" class="feedback warn">表单内容已发生变化，右侧预览还是上一次生成结果，建议重新执行“校验并预览”。</p>

        <div class="preview-facts">
          <article v-for="fact in operationFacts" :key="fact.label" class="fact" :class="fact.tone"><span>{{ fact.label }}</span><strong>{{ fact.value }}</strong></article>
        </div>

        <div class="meta">
          <div><span>目标文件</span><strong>{{ targetPath || '尚未生成' }}</strong></div>
          <div v-if="savedPath"><span>最近写入</span><strong>{{ savedPath }}</strong></div>
          <div v-if="previewQuestion"><span>题目标识</span><strong>{{ previewQuestion.year }} / {{ previewQuestion.questionId }} / {{ previewQuestion.subject }}</strong></div>
        </div>

        <div v-if="sourceSummary" class="status-row">
          <span class="status-chip" :class="sourceSummary.hasMarkdown ? 'success' : 'neutral'">{{ sourceSummary.hasMarkdown ? '已找到 Markdown' : '未找到 Markdown' }}</span>
          <span class="status-chip" :class="sourceSummary.hasDatabase ? 'success' : 'neutral'">{{ sourceSummary.hasDatabase ? '已同步数据库' : '数据库暂无此题' }}</span>
          <span class="status-chip" :class="syncStatusTone(sourceSummary.syncStatus)">{{ formatSyncStatus(sourceSummary.syncStatus) }}</span>
        </div>

        <template v-if="previewQuestion">
          <div class="panel preview-block">
            <div class="row between">
              <div><h3>{{ previewQuestion.title }}</h3><p class="muted small">知识点：{{ previewQuestion.pointIds.join(' / ') }}</p></div>
              <span class="type-badge">{{ previewQuestion.type }}</span>
            </div>
            <section class="preview-section"><h4>题干</h4><div class="markdown-content" v-html="renderMarkdown(previewQuestion.stem)"></div></section>
            <section v-if="previewQuestion.type === 'choice'" class="preview-section">
              <h4>选项</h4>
              <div class="render-option-list">
                <article v-for="option in previewQuestion.options" :key="option.key" class="render-option">
                  <span class="option-key">{{ option.key }}</span>
                  <div class="markdown-content" v-html="renderMarkdown(option.text)"></div>
                </article>
              </div>
              <p class="muted small">答案：{{ previewQuestion.answer }}</p>
            </section>
            <section v-else-if="previewQuestion.subQuestions.length" class="preview-section">
              <h4>小问列表</h4>
              <ul class="sub-list"><li v-for="item in previewQuestion.subQuestions" :key="item.id">{{ item.stem }}</li></ul>
            </section>
            <section class="preview-section"><h4>解析</h4><div class="markdown-content" v-html="renderMarkdown(previewQuestion.analysis)"></div></section>
          </div>

          <div class="panel preview-block">
            <div class="row between"><h3>生成的 Markdown</h3><span class="muted small">与现有导题脚本兼容</span></div>
            <pre>{{ markdownOutput }}</pre>
          </div>
        </template>

        <div v-else class="empty">先在左侧填写题目并点击“校验并预览”，这里会展示后端生成结果。</div>
      </section>
    </main>
  </div>
</template>

<style scoped>
:global(body){background:radial-gradient(circle at top left,rgba(59,130,246,.12),transparent 22%),radial-gradient(circle at top right,rgba(16,185,129,.12),transparent 22%),linear-gradient(180deg,#f8fbff 0%,#eef4fb 100%)}
:global(#app){max-width:none;margin:0;padding:0}
.page{min-height:100vh;padding:24px;color:#1e293b}.panel{border:1px solid rgba(148,163,184,.2);border-radius:24px;background:rgba(255,255,255,.88);box-shadow:0 20px 48px rgba(15,23,42,.08);backdrop-filter:blur(12px)}.topbar,.hero,.card{padding:22px}.topbar,.hero{margin-bottom:18px}.topbar,.row,.between{display:flex;gap:12px}.topbar,.between{justify-content:space-between;align-items:flex-start}.row{align-items:center}.wrap{flex-wrap:wrap}.brand{margin:0;display:inline-flex;align-items:baseline;gap:.16rem;font-family:'Fira Code','Courier New',Consolas,Monaco,monospace;font-weight:600}.brand-number{color:#2563eb;font-weight:800}.decor{color:#cbd5e1}.caret{width:.65em;height:2px;margin-left:.08rem;background:#2563eb;border-radius:2px;animation:blink 1.15s steps(1,end) infinite}
.pill-row{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:10px}.pill,.status-chip{display:inline-flex;align-items:center;border-radius:999px;padding:8px 12px;font-size:12px;font-weight:800}.pill{background:#eff6ff;color:#1d4ed8}.muted-pill{background:#f8fafc;color:#475569}
.logout-btn{padding-inline:14px}
.hero{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(260px,.9fr);gap:18px}.metric-grid,.preview-facts,.fact-grid{display:grid;gap:12px}.metric-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.metric,.fact,.preview-block,.meta,.section,.option-card,.render-option{border:1px solid #e5edf7;border-radius:18px;background:#fcfdff}.metric,.fact,.section,.preview-block{padding:16px}.metric span,.fact span,.meta span,.section-head span,.muted,.small{color:#64748b}.metric span,.fact span,.meta span,label span,.answer-select span{font-size:12px;font-weight:700}.metric strong,.fact strong,.meta strong{display:block;margin-top:6px;color:#0f172a;line-height:1.6}.kicker{margin:0 0 6px;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#2563eb}
.workspace,.utility-grid,.grid2,.form-grid,.option-grid,.point-grid{display:grid;gap:18px}.workspace{grid-template-columns:minmax(0,1.1fr) minmax(360px,.9fr)}.left-column{display:grid;gap:18px}.utility-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.grid2{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:14px}.form-grid{grid-template-columns:repeat(4,minmax(0,1fr));margin-top:12px}.option-grid{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:12px}.point-grid{grid-template-columns:repeat(auto-fit,minmax(180px,1fr));margin-top:12px}.full{grid-column:1/-1}
label,.answer-select{display:grid;gap:8px}input,select,textarea{width:100%;border:1px solid #dbe3ee;border-radius:16px;background:#fff;color:#0f172a;font:inherit;padding:12px 14px;transition:border-color .2s ease,box-shadow .2s ease}textarea{resize:vertical;min-height:96px}input:focus,select:focus,textarea:focus{outline:none;border-color:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.15)}
.ghost-btn,.primary-btn,.link-btn,.point-chip{cursor:pointer;transition:all .18s ease}.ghost-btn,.primary-btn{border-radius:999px;padding:10px 16px;font-size:13px;font-weight:800}.ghost-btn{border:1px solid #dbe3ee;background:#fff;color:#334155}.ghost-btn.strong{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.primary-btn{border:1px solid #2563eb;background:linear-gradient(180deg,#2563eb 0%,#1d4ed8 100%);color:#fff;box-shadow:0 12px 24px rgba(37,99,235,.22)}.ghost-btn:hover,.primary-btn:hover,.point-chip:hover{transform:translateY(-1px)}.ghost-btn:disabled,.primary-btn:disabled,.link-btn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none}
.point-chip{text-align:left;border:1px solid #dbe3ee;border-radius:16px;background:#fff;padding:10px 12px}.point-chip span{display:block;color:#2563eb;font-size:12px;font-weight:800}.point-chip small,.check-item small,.sub-list,.markdown-content :deep(p){line-height:1.7}.point-chip.active{border-color:#60a5fa;background:#eff6ff;box-shadow:0 10px 18px rgba(59,130,246,.12)}.section+.section{margin-top:16px}.section-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;margin-bottom:12px}
.section-actions{justify-content:flex-end}.field-helper{margin:0 0 12px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.check-list{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:10px}.check-item{display:flex;gap:12px;align-items:flex-start;border:1px solid #e5edf7;border-radius:16px;padding:12px 14px;background:#fcfdff}.check-item.ok{background:#f0fdf4;border-color:#bbf7d0}.check-item.pending{background:#fffbeb;border-color:#fde68a}.dot{width:24px;height:24px;flex-shrink:0;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;background:#e2e8f0;color:#334155;font-weight:800}.check-item.ok .dot{background:#16a34a;color:#fff}.check-item.pending .dot{background:#f59e0b;color:#fff}
.toolbar{display:flex;justify-content:space-between;gap:16px;align-items:center;margin-top:18px}.feedback{margin:14px 0 0;border-radius:14px;padding:12px 14px;font-size:13px}.feedback.error{background:#fef2f2;color:#b91c1c}.feedback.success{background:#f0fdf4;color:#166534}.feedback.info{background:#eff6ff;color:#1d4ed8}.feedback.warn{background:#fffbeb;color:#b45309}
.fact-grid,.preview-facts{margin-top:14px}.fact.success,.status-chip.success{background:#dcfce7;border-color:#bbf7d0;color:#166534}.fact.warn,.status-chip.warn{background:#ffedd5;border-color:#fdba74;color:#c2410c}.fact.info,.status-chip.info{background:#dbeafe;border-color:#bfdbfe;color:#1d4ed8}.fact.neutral,.status-chip.neutral{background:#f1f5f9;color:#475569}.meta{display:grid;gap:12px;margin-top:16px;padding:16px}.status-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}
.preview-block{margin-top:18px}.type-badge{border-radius:999px;padding:6px 10px;background:#e2e8f0;color:#334155;font-size:12px;font-weight:800}.preview-section+.preview-section{margin-top:18px}.render-option-list{display:grid;gap:10px}.render-option{display:flex;gap:10px;padding:12px;background:#fff}.option-key{width:28px;height:28px;flex-shrink:0;border-radius:999px;background:#dbeafe;color:#1d4ed8;display:inline-flex;align-items:center;justify-content:center;font-size:13px;font-weight:800}.link-btn{border:none;background:transparent;color:#2563eb;font-size:12px;font-weight:700}.sub-list{margin:0;padding-left:18px;color:#334155}
.markdown-content :deep(pre){margin:.45rem 0;padding:.7rem .8rem;border-radius:12px;background:#0f172a;overflow-x:auto}.markdown-content :deep(pre code){color:#e2e8f0}.markdown-content :deep(code:not(pre code)){background:#e2e8f0;border-radius:6px;padding:.08rem .32rem}.markdown-content :deep(img){max-width:100%;border-radius:12px}.preview-block pre{margin:12px 0 0;max-height:420px;overflow:auto;border-radius:16px;background:#0f172a;color:#e2e8f0;padding:18px;white-space:pre-wrap;word-break:break-word}.empty{min-height:320px;display:grid;place-items:center;text-align:center;color:#64748b;border:1px dashed #cbd5e1;border-radius:20px;background:#f8fafc;margin-top:18px}
@keyframes blink{0%,46%{opacity:1}47%,100%{opacity:0}}
@media (max-width:1280px){.hero,.workspace,.utility-grid{grid-template-columns:1fr}}
@media (max-width:860px){.page{padding:16px}.topbar,.row,.between,.toolbar,.section-head{flex-direction:column;align-items:flex-start}.metric-grid,.form-grid,.option-grid,.grid2,.preview-facts,.fact-grid{grid-template-columns:1fr}.topbar,.hero,.card{padding:18px}}
</style>
