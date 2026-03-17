<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { getOrderedPointEntriesBySubject } from '../data/questionBank/syllabus'
import { useMarkdownRuntime } from '../composables/useMarkdownRuntime'
import { previewQuestionDraft, uploadQuestionImage } from './services/adminAuthoringApi'
import { getAdminQuestionDetail, listAdminQuestions, updateAdminQuestion } from './services/adminQuestionsApi'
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

function createDefaultOptions(count = 4) {
  return optionAlphabet.slice(0, count).map((key) => ({ key, text: '' }))
}

function createEmptyForm() {
  return {
    year: new Date().getFullYear(),
    questionId: 1,
    type: 'choice',
    subject: 'ds',
    title: '',
    pointIdsText: '',
    stem: '',
    analysis: '',
    answer: 'A'
  }
}

const filters = reactive({
  year: '',
  subject: '',
  keyword: ''
})
const form = reactive(createEmptyForm())
const options = reactive(createDefaultOptions())
const subQuestionText = ref('')
const originalIdentity = ref({ year: 0, questionId: 0 })
const selectedQuestionUid = ref('')
const selectedSummary = ref(null)
const sourceSummary = ref(null)
const relationSummary = ref(null)
const migrationSummary = ref(null)
const markdownOutput = ref('')
const targetPath = ref('')
const preview = ref(null)
const successText = ref('')
const errorText = ref('')
const uploadingImage = ref(false)
const stemTextareaRef = ref(null)
const analysisTextareaRef = ref(null)
const stemSelection = ref({ start: 0, end: 0 })
const analysisSelection = ref({ start: 0, end: 0 })
const loadingList = ref(false)
const loadingDetail = ref(false)
const saving = ref(false)
const previewing = ref(false)
const items = ref([])
const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

const pointIds = computed(() =>
  String(form.pointIdsText || '')
    .split(/[\s,，;；]+/)
    .map((item) => item.trim())
    .filter(Boolean)
)
const pointSuggestions = computed(() => getOrderedPointEntriesBySubject(subjectNameMap[form.subject] || ''))
const choiceOptions = computed(() =>
  options
    .map((item) => ({ key: item.key, text: item.text }))
    .filter((item) => item.key.trim() || item.text.trim())
)
const availableAnswerKeys = computed(() => choiceOptions.value.filter((item) => item.text.trim()).map((item) => item.key))
const subQuestions = computed(() =>
  subQuestionText.value
    .split('\n')
    .map((line, index) => ({ id: index + 1, stem: line.trim() }))
    .filter((item) => item.stem)
)
const isChoice = computed(() => form.type === 'choice')
const selectedQuestionLabel = computed(() => {
  if (!selectedSummary.value) return '未选择题目'
  return `${selectedSummary.value.year} · 第 ${selectedSummary.value.questionId} 题`
})
const countsLine = computed(() => {
  const meta = relationSummary.value
  if (!meta) return '题目详情读取后，这里会显示评论、作答和错题关联数量。'
  return `评论 ${meta.commentCount} · 标签 ${meta.tagCount} · 错题 ${meta.wrongBookCount} · 作答 ${meta.submissionCount}`
})
const identityChanged = computed(
  () =>
    Boolean(selectedQuestionUid.value) &&
    (Number(form.year) !== Number(originalIdentity.value.year) ||
      Number(form.questionId) !== Number(originalIdentity.value.questionId))
)

function clearFeedback() {
  successText.value = ''
  errorText.value = ''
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

function ensureAnswerStillValid() {
  if (!availableAnswerKeys.value.includes(form.answer)) {
    form.answer = availableAnswerKeys.value[0] || 'A'
  }
}

function replaceOptions(nextOptions, minimumCount = 4) {
  const sourceItems = Array.isArray(nextOptions) ? nextOptions : []
  const count = Math.max(Math.min(Math.max(sourceItems.length, minimumCount), MAX_CHOICE_OPTIONS), 2)
  const next = optionAlphabet.slice(0, count).map((key, index) => ({ key, text: String(sourceItems[index]?.text || '') }))
  options.splice(0, options.length, ...next)
  ensureAnswerStillValid()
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
    subQuestions: isChoice.value ? [] : subQuestions.value
  }
}

function applyQuestion(question) {
  form.year = Number(question.year)
  form.questionId = Number(question.questionId)
  form.type = question.type
  form.subject = question.subject
  form.title = question.title || ''
  form.pointIdsText = Array.isArray(question.pointIds) ? question.pointIds.join(', ') : ''
  form.stem = question.stem || ''
  form.analysis = question.analysis || ''
  form.answer = question.answer || 'A'
  if (question.type === 'choice') {
    replaceOptions(question.options || [], 4)
    subQuestionText.value = ''
  } else {
    replaceOptions(createDefaultOptions(), 4)
    subQuestionText.value = Array.isArray(question.subQuestions)
      ? question.subQuestions.map((item) => item.stem).filter(Boolean).join('\n')
      : ''
  }
  originalIdentity.value = {
    year: Number(question.year),
    questionId: Number(question.questionId)
  }
  ensureAnswerStillValid()
}

function formatSourceSummary(summary) {
  if (!summary) return '未加载'
  if (summary.syncStatus === 'synced') return 'Markdown / 数据库已对齐'
  if (summary.syncStatus === 'mismatch') return 'Markdown 与数据库不一致'
  if (summary.syncStatus === 'database-only') return '仅数据库存在'
  if (summary.syncStatus === 'markdown-only') return '仅 Markdown 存在'
  return '待检查'
}

function subjectLabel(subject) {
  return subjectNameMap[subject] || subject
}

async function loadList({ autoSelect = true, preserveFeedback = false } = {}) {
  loadingList.value = true
  if (!preserveFeedback) {
    clearFeedback()
  }
  try {
    const response = await listAdminQuestions(filters, props.accessToken)
    items.value = Array.isArray(response?.items) ? response.items : []
    if (autoSelect && items.value.length > 0) {
      const preferredUid =
        items.value.find((item) => item.questionUid === selectedQuestionUid.value)?.questionUid || items.value[0].questionUid
      await loadDetail(preferredUid)
    }
    if (!items.value.length) {
      selectedQuestionUid.value = ''
      selectedSummary.value = null
      sourceSummary.value = null
      relationSummary.value = null
      migrationSummary.value = null
      markdownOutput.value = ''
      targetPath.value = ''
      preview.value = null
    }
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    setMessage('error', error?.message || '题库列表加载失败，请稍后重试')
  } finally {
    loadingList.value = false
  }
}

async function loadDetail(questionUid) {
  if (!questionUid) return
  loadingDetail.value = true
  clearFeedback()
  try {
    const response = await getAdminQuestionDetail(questionUid, props.accessToken)
    selectedQuestionUid.value = questionUid
    selectedSummary.value = response.question
    sourceSummary.value = response.sourceSummary || null
    relationSummary.value = response.relationSummary || null
    migrationSummary.value = null
    markdownOutput.value = response.markdown || ''
    targetPath.value = response.targetPath || ''
    preview.value = response
    applyQuestion(response.question)
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    setMessage('error', error?.message || '题目详情加载失败，请稍后重试')
  } finally {
    loadingDetail.value = false
  }
}

async function runPreview() {
  previewing.value = true
  clearFeedback()
  try {
    const response = await previewQuestionDraft(buildPayload(), props.accessToken)
    preview.value = response
    markdownOutput.value = response.markdown || ''
    targetPath.value = response.targetPath || ''
    setMessage('success', response.message || '预览已更新')
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    try {
      const localPreview = buildLocalPreviewResponse(buildPayload())
      preview.value = localPreview
      markdownOutput.value = localPreview.markdown || ''
      targetPath.value = localPreview.targetPath || ''
      setMessage('success', localPreview.message || '已切换为本地预览')
    } catch (localError) {
      setMessage('error', localError?.message || error?.message || '题目预览失败，请检查字段')
    }
  } finally {
    previewing.value = false
  }
}

async function saveChanges() {
  if (!selectedQuestionUid.value) return
  saving.value = true
  clearFeedback()
  try {
    const previousYear = Number(originalIdentity.value.year)
    const response = await updateAdminQuestion(selectedQuestionUid.value, buildPayload(), props.accessToken)
    selectedSummary.value = response.question
    sourceSummary.value = response.sourceSummary || null
    relationSummary.value = response.relationSummary || null
    migrationSummary.value = response.migrationSummary || null
    markdownOutput.value = response.markdown || ''
    targetPath.value = response.targetPath || ''
    preview.value = response
    emitQuestionBankUpdate({
      affectedYears: [previousYear, Number(response?.question?.year)],
      questionUid: response?.question?.questionUid || selectedQuestionUid.value,
      reason: 'admin-question-update'
    })
    applyQuestion(response.question)
    setMessage('success', response.message || '题目已保存')
    await loadList({ autoSelect: false, preserveFeedback: true })
  } catch (error) {
    if (error?.status === 401 || error?.status === 403) {
      emit('auth-expired')
      setMessage('error', error?.message || '后台登录已失效，请重新登录')
      return
    }
    setMessage('error', error?.message || '题目保存失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

function togglePoint(pointId) {
  const nextSet = new Set(pointIds.value)
  if (nextSet.has(pointId)) nextSet.delete(pointId)
  else nextSet.add(pointId)
  form.pointIdsText = Array.from(nextSet).join(', ')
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

function rememberStemSelection(event) {
  const target = event?.target || stemTextareaRef.value
  if (!target) return
  stemSelection.value = {
    start: Number.isInteger(target.selectionStart) ? target.selectionStart : String(form.stem || '').length,
    end: Number.isInteger(target.selectionEnd) ? target.selectionEnd : String(form.stem || '').length
  }
}

function rememberAnalysisSelection(event) {
  const target = event?.target || analysisTextareaRef.value
  if (!target) return
  analysisSelection.value = {
    start: Number.isInteger(target.selectionStart) ? target.selectionStart : String(form.analysis || '').length,
    end: Number.isInteger(target.selectionEnd) ? target.selectionEnd : String(form.analysis || '').length
  }
}

function insertMarkdownIntoStem(selection, markdown, textarea) {
  const result = buildMarkdownInsertion(form.stem, selection, markdown)
  if (!result) return

  form.stem = result.value
  stemSelection.value = { start: result.caret, end: result.caret }
  focusTextareaAtCaret(textarea || stemTextareaRef.value, result.caret)
}

function insertMarkdownIntoAnalysis(selection, markdown, textarea) {
  const result = buildMarkdownInsertion(form.analysis, selection, markdown)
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

async function handleStemPaste(event) {
  const imageFile = getClipboardImageFile(event)
  if (!imageFile || uploadingImage.value) return

  event.preventDefault()
  const textarea = event?.target
  const selection = {
    start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(form.stem || '').length,
    end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(form.stem || '').length
  }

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

  await uploadQuestionImageAndInsert({
    file: imageFile,
    onSuccess(markdown) {
      insertMarkdownIntoAnalysis(selection, markdown, textarea)
    }
  })
}

onMounted(async () => {
  await ensureMarkdownRuntime()
  await loadList()
})
</script>

<template>
  <div class="page">
    <header class="panel topbar">
      <div>
        <h1 class="brand">
          <span class="decor">&lt;</span><span class="brand-number">408</span><span>题库管理台</span><span class="decor">/&gt;</span><span class="caret"></span>
        </h1>
        <p class="muted">这里负责查题、精细修改和迁移保存。改年份或题号时，会保留稳定题目标识并同步历史学习记录。</p>
      </div>
      <div class="pill-row">
        <span class="pill">身份 {{ props.adminUser?.role || 'admin' }}</span>
        <span class="pill">当前题目 {{ selectedQuestionLabel }}</span>
        <button type="button" class="ghost-btn logout-btn" @click="emit('logout')">退出后台</button>
      </div>
    </header>

    <section class="panel filters-card">
      <div>
        <p class="kicker">Question Library</p>
        <h2>筛选并定位题目</h2>
      </div>
      <div class="filters-grid">
        <label>
          <span>年份</span>
          <input v-model="filters.year" type="number" min="2000" max="2100" placeholder="全部年份" />
        </label>
        <label>
          <span>学科</span>
          <select v-model="filters.subject">
            <option value="">全部学科</option>
            <option value="ds">ds / 数据结构</option>
            <option value="co">co / 组成原理</option>
            <option value="os">os / 操作系统</option>
            <option value="cn">cn / 计算机网络</option>
          </select>
        </label>
        <label class="wide">
          <span>关键词</span>
          <input v-model="filters.keyword" type="text" placeholder="按标题或题干搜索" />
        </label>
      </div>
      <div class="row wrap">
        <button type="button" class="primary-btn" :disabled="loadingList" @click="loadList()">
          {{ loadingList ? '查询中...' : '刷新题库列表' }}
        </button>
        <span class="muted small">共 {{ items.length }} 道候选题目，先选中再进入精细编辑。</span>
      </div>
    </section>

    <main class="workspace">
      <aside class="panel side-list">
        <div class="row between side-head">
          <div>
            <p class="kicker">Results</p>
            <h3>题目列表</h3>
          </div>
          <span class="pill">{{ items.length }} 题</span>
        </div>

        <div v-if="!items.length" class="empty-list">当前筛选下没有题目。</div>

        <button
          v-for="item in items"
          :key="item.questionUid"
          type="button"
          class="question-card"
          :class="{ active: item.questionUid === selectedQuestionUid }"
          @click="loadDetail(item.questionUid)"
        >
          <div class="row between">
            <strong>{{ item.year }} · 第 {{ item.questionId }} 题</strong>
            <span class="type-pill">{{ item.type === 'choice' ? '选择题' : '主观题' }}</span>
          </div>
          <p class="title">{{ item.title }}</p>
          <div class="meta-row">
            <span>{{ subjectLabel(item.subject) }}</span>
            <span>{{ formatSourceSummary(item.sourceSummary) }}</span>
          </div>
          <div class="meta-row compact">
            <span>评论 {{ item.relationSummary?.commentCount || 0 }}</span>
            <span>标签 {{ item.relationSummary?.tagCount || 0 }}</span>
            <span>错题 {{ item.relationSummary?.wrongBookCount || 0 }}</span>
            <span>作答 {{ item.relationSummary?.submissionCount || 0 }}</span>
          </div>
        </button>
      </aside>

      <section class="panel editor-card">
        <div class="row between section-headline">
          <div>
            <p class="kicker">Edit Workspace</p>
            <h2>精细编辑</h2>
            <p class="muted small">编辑内容后可以先预览，再决定是否保存。改年份/题号时会触发迁移保存。</p>
          </div>
          <div class="row wrap">
            <button type="button" class="ghost-btn" :disabled="previewing || !selectedQuestionUid" @click="runPreview">
              {{ previewing ? '预览中...' : '预览修改' }}
            </button>
            <button type="button" class="primary-btn" :disabled="saving || !selectedQuestionUid" @click="saveChanges">
              {{ saving ? '保存中...' : '保存题目' }}
            </button>
          </div>
        </div>

        <div class="meta-banner">
          <div><span>题目标识</span><strong>{{ selectedQuestionUid || '未选择' }}</strong></div>
          <div><span>同步状态</span><strong>{{ formatSourceSummary(sourceSummary) }}</strong></div>
          <div><span>关联数据</span><strong>{{ countsLine }}</strong></div>
        </div>

        <div v-if="identityChanged" class="warning-card">
          <strong>正在修改题目标识</strong>
          <p>当前会把题目从 {{ originalIdentity.year }} / {{ originalIdentity.questionId }} 迁移到 {{ form.year }} / {{ form.questionId }}，并同步更新标签、错题和作答记录。</p>
        </div>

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
          <label class="full"><span>标题</span><input v-model="form.title" type="text" placeholder="请输入题目标题" /></label>
          <label class="full">
            <span>知识点标签</span>
            <textarea v-model="form.pointIdsText" rows="2" placeholder="支持逗号、空格或换行分隔"></textarea>
          </label>
        </div>

        <section class="sub-section">
          <div class="row between">
            <div>
              <h3>考点标签</h3>
              <p class="muted small">这里改的是题目的 pointIds，不会改用户自己的学习标签。</p>
            </div>
            <span class="pill">{{ pointIds.length }} 个</span>
          </div>
          <div class="point-grid">
            <button
              v-for="point in pointSuggestions"
              :key="point.id"
              type="button"
              class="point-chip"
              :class="{ active: pointIds.includes(point.id) }"
              @click="togglePoint(point.id)"
            >
              <strong>{{ point.id }}</strong>
              <span>{{ point.name }}</span>
            </button>
          </div>
        </section>

        <section class="sub-section">
          <div class="row between">
            <div>
              <h3>题目正文</h3>
              <p class="muted small">题干与解析仍然支持 Markdown、公式、代码块，也支持直接粘贴图片。</p>
            </div>
          </div>
          <div class="form-grid">
            <label class="full">
              <span>题干</span>
              <textarea
                ref="stemTextareaRef"
                v-model="form.stem"
                rows="8"
                placeholder="请输入题干内容"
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
                rows="6"
                placeholder="请输入解析"
                @focus="rememberAnalysisSelection"
                @click="rememberAnalysisSelection"
                @keyup="rememberAnalysisSelection"
                @paste="handleAnalysisPaste"
                @select="rememberAnalysisSelection"
              ></textarea>
            </label>
          </div>
        </section>

        <section v-if="isChoice" class="sub-section">
          <div class="row between">
            <div>
              <h3>选择题结构</h3>
              <p class="muted small">最多 6 个选项，答案必须命中有效选项；选项输入框也支持直接粘贴图片。</p>
            </div>
            <button type="button" class="ghost-btn" :disabled="options.length >= MAX_CHOICE_OPTIONS" @click="addOption">新增选项</button>
          </div>
          <div class="option-grid">
            <div v-for="(option, index) in options" :key="option.key" class="option-card">
              <div class="row between">
                <strong>{{ option.key }}</strong>
                <button type="button" class="text-btn" :disabled="options.length <= 2" @click="removeOption(index)">删除</button>
              </div>
              <textarea v-model="option.text" rows="3" :placeholder="`选项 ${option.key}`" @paste="handleOptionPaste(option, $event)"></textarea>
            </div>
          </div>
          <label class="answer-field">
            <span>正确答案</span>
            <select v-model="form.answer">
              <option v-for="key in availableAnswerKeys" :key="key" :value="key">{{ key }}</option>
            </select>
          </label>
        </section>

        <section v-else class="sub-section">
          <div class="row between">
            <div>
              <h3>主观题小问</h3>
              <p class="muted small">一行一个小问，保存时会转成 `subQuestions`。</p>
            </div>
          </div>
          <textarea v-model="subQuestionText" rows="6" placeholder="例如：\n写出 Need 矩阵\n判断系统是否安全"></textarea>
        </section>

        <section class="preview-grid">
          <article class="preview-card">
            <div class="row between">
              <div>
                <h3>渲染预览</h3>
                <p class="muted small">方便确认题干、解析和公式渲染结果。</p>
              </div>
              <span class="pill">{{ targetPath || '未生成路径' }}</span>
            </div>
            <div class="preview-question">
              <strong>{{ form.year }} · 第 {{ form.questionId }} 题 · {{ subjectLabel(form.subject) }}</strong>
              <h4>{{ form.title || '未填写标题' }}</h4>
              <div class="markdown-box" v-html="renderMarkdown(form.stem || '题干待填写')"></div>
              <div v-if="isChoice" class="choice-preview">
                <div v-for="option in choiceOptions" :key="option.key" class="choice-preview-item">
                  <span>{{ option.key }}</span>
                  <div v-html="renderMarkdown(option.text || '待填写选项')"></div>
                </div>
              </div>
              <div v-else class="subjective-preview">
                <div v-for="item in subQuestions" :key="item.id" class="subjective-line">{{ item.id }}. {{ item.stem }}</div>
              </div>
              <div class="analysis-box" v-html="renderMarkdown(form.analysis || '解析待填写')"></div>
            </div>
          </article>

          <article class="preview-card">
            <div class="row between">
              <div>
                <h3>保存结果与迁移摘要</h3>
                <p class="muted small">这里会显示本次保存生成的 Markdown 和迁移情况。</p>
              </div>
            </div>
            <div class="info-stack">
              <div class="info-line"><span>题目标识</span><strong>{{ selectedQuestionUid || '--' }}</strong></div>
              <div class="info-line"><span>输出路径</span><strong>{{ targetPath || '--' }}</strong></div>
              <div class="info-line"><span>同步状态</span><strong>{{ formatSourceSummary(sourceSummary) }}</strong></div>
            </div>

            <div v-if="migrationSummary" class="migration-card">
              <strong>{{ migrationSummary.identityChanged ? '已完成迁移保存' : '已完成内容更新' }}</strong>
              <p>标签 {{ migrationSummary.tagCount || migrationSummary.tags || 0 }} · 错题 {{ migrationSummary.wrongBookCount || migrationSummary.wrongBookItems || 0 }} · 作答 {{ migrationSummary.submissionCount || migrationSummary.submissions || 0 }}</p>
              <p class="muted small">{{ migrationSummary.oldPath }} → {{ migrationSummary.newPath }}</p>
            </div>

            <textarea class="markdown-output" :value="markdownOutput" readonly rows="18"></textarea>
          </article>
        </section>

        <p v-if="successText" class="feedback success">{{ successText }}</p>
        <p v-if="errorText" class="feedback error">{{ errorText }}</p>
      </section>
    </main>
  </div>
</template>

<style scoped>
.page {
  display: grid;
  gap: 18px;
}

.panel {
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 24px 56px rgba(15, 23, 42, 0.08);
  padding: 24px;
}

.topbar,
.filters-card,
.side-list,
.editor-card {
  backdrop-filter: blur(12px);
}

.brand {
  display: inline-flex;
  align-items: baseline;
  gap: 0.18rem;
  margin: 0;
  color: #0f172a;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 1.55rem;
  font-weight: 600;
}

.brand-number {
  color: #2563eb;
  font-weight: 800;
}

.decor {
  color: #cbd5e1;
}

.caret {
  width: 0.75em;
  height: 2px;
  margin-left: 0.08rem;
  background: #2563eb;
  border-radius: 2px;
  animation: caret-blink 1.15s steps(1, end) infinite;
}

@keyframes caret-blink {
  0%,
  46% {
    opacity: 1;
  }
  47%,
  100% {
    opacity: 0;
  }
}

.kicker {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #2563eb;
}

.muted {
  color: #64748b;
  line-height: 1.6;
}

.small {
  font-size: 13px;
}

.row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.between {
  justify-content: space-between;
}

.wrap {
  flex-wrap: wrap;
}

.pill-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.pill,
.type-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #dbe3ee;
  border-radius: 999px;
  padding: 6px 12px;
  background: #f8fafc;
  color: #334155;
  font-size: 12px;
  font-weight: 700;
}

.type-pill {
  background: #eff6ff;
  border-color: #bfdbfe;
  color: #1d4ed8;
}

.primary-btn,
.ghost-btn,
.text-btn {
  border-radius: 999px;
  font-weight: 800;
  cursor: pointer;
}

.primary-btn {
  border: 1px solid #2563eb;
  background: linear-gradient(180deg, #2563eb 0%, #1d4ed8 100%);
  color: #fff;
  padding: 12px 16px;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.22);
}

.ghost-btn,
.text-btn {
  border: 1px solid #dbe3ee;
  background: #fff;
  color: #334155;
}

.ghost-btn {
  padding: 11px 15px;
}

.text-btn {
  padding: 6px 10px;
}

.logout-btn {
  margin-left: auto;
}

.primary-btn:disabled,
.ghost-btn:disabled,
.text-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.filters-grid,
.form-grid {
  display: grid;
  gap: 14px;
}

.filters-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin: 14px 0;
}

.filters-grid .wide,
.form-grid .full {
  grid-column: 1 / -1;
}

.filters-grid label,
.form-grid label,
.answer-field {
  display: grid;
  gap: 8px;
}

label span,
.answer-field span,
.sub-section h3,
.preview-card h3,
.side-head h3 {
  color: #334155;
  font-size: 14px;
  font-weight: 800;
}

input,
select,
textarea {
  width: 100%;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #0f172a;
  font: inherit;
  padding: 12px 14px;
}

input:focus,
select:focus,
textarea:focus {
  outline: none;
  border-color: #60a5fa;
  box-shadow: 0 0 0 4px rgba(96, 165, 250, 0.15);
}

.workspace {
  display: grid;
  grid-template-columns: 360px minmax(0, 1fr);
  gap: 18px;
}

.side-list {
  display: grid;
  gap: 12px;
  align-content: start;
  max-height: 75vh;
  overflow: auto;
}

.question-card {
  display: grid;
  gap: 8px;
  text-align: left;
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  padding: 14px;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.question-card:hover,
.question-card.active {
  border-color: #93c5fd;
  box-shadow: 0 16px 30px rgba(37, 99, 235, 0.12);
  transform: translateY(-1px);
}

.question-card .title {
  margin: 0;
  color: #0f172a;
  font-size: 14px;
  font-weight: 700;
}

.meta-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  color: #64748b;
  font-size: 12px;
}

.meta-row.compact span {
  padding: 3px 8px;
  border-radius: 999px;
  background: #f8fafc;
}

.empty-list {
  border: 1px dashed #dbe3ee;
  border-radius: 18px;
  padding: 18px;
  color: #64748b;
  text-align: center;
}

.editor-card {
  display: grid;
  gap: 18px;
}

.section-headline h2 {
  margin: 0;
  color: #0f172a;
}

.meta-banner,
.info-stack {
  display: grid;
  gap: 10px;
  border: 1px solid #e5eaf2;
  border-radius: 18px;
  background: #fbfdff;
  padding: 14px;
}

.meta-banner {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.meta-banner div,
.info-line {
  display: grid;
  gap: 4px;
}

.meta-banner span,
.info-line span {
  color: #64748b;
  font-size: 12px;
}

.meta-banner strong,
.info-line strong {
  color: #0f172a;
  word-break: break-word;
}

.warning-card,
.migration-card {
  border-radius: 18px;
  padding: 14px 16px;
}

.warning-card {
  border: 1px solid #fdba74;
  background: #fff7ed;
  color: #9a3412;
}

.migration-card {
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.warning-card p,
.migration-card p {
  margin: 6px 0 0;
}

.sub-section {
  display: grid;
  gap: 12px;
  border: 1px solid #e5eaf2;
  border-radius: 20px;
  background: #fbfcfe;
  padding: 16px;
}

.point-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}

.point-chip {
  display: grid;
  gap: 4px;
  text-align: left;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  color: #334155;
  padding: 12px;
  cursor: pointer;
}

.point-chip.active {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.option-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.option-card {
  display: grid;
  gap: 8px;
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  padding: 12px;
}

.preview-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.preview-card {
  display: grid;
  gap: 14px;
  border: 1px solid #e5eaf2;
  border-radius: 20px;
  background: #fbfdff;
  padding: 16px;
}

.preview-question {
  display: grid;
  gap: 12px;
}

.preview-question h4 {
  margin: 0;
  color: #0f172a;
}

.markdown-box,
.analysis-box,
.choice-preview-item,
.subjective-line {
  border: 1px solid #dbe3ee;
  border-radius: 16px;
  background: #fff;
  padding: 12px;
}

.choice-preview,
.subjective-preview {
  display: grid;
  gap: 10px;
}

.choice-preview-item {
  display: grid;
  gap: 8px;
}

.choice-preview-item span {
  color: #1d4ed8;
  font-weight: 800;
}

.markdown-output {
  min-height: 320px;
  font-family: 'Fira Code', 'Courier New', Consolas, Monaco, monospace;
  font-size: 12px;
}

.feedback {
  margin: 0;
  border-radius: 16px;
  padding: 12px 14px;
  font-size: 13px;
  font-weight: 700;
}

.feedback.success {
  background: #ecfdf5;
  color: #047857;
}

.feedback.error {
  background: #fef2f2;
  color: #b91c1c;
}

@media (max-width: 1180px) {
  .workspace,
  .preview-grid,
  .option-grid,
  .meta-banner,
  .filters-grid {
    grid-template-columns: 1fr;
  }
}
</style>
