<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import SubjectiveGradingRubricPanel from './SubjectiveGradingRubricPanel.vue'
import { applyMarkdownToolbarAction } from '../../utils/markdownToolbar'

const props = defineProps({
  form: { type: Object, required: true },
  options: { type: Array, required: true },
  examOptions: { type: Array, required: true },
  pointSuggestions: { type: Array, required: true },
  selectedPointEntries: { type: Array, required: true },
  filteredPointSuggestions: { type: Array, required: true },
  pointIds: { type: Array, required: true },
  sectionOptions: { type: Array, required: true },
  questionTypeOptions: { type: Array, required: true },
  answerTypeOptions: { type: Array, required: true },
  isChoice: { type: Boolean, default: true },
  availableAnswerKeys: { type: Array, required: true },
  maxChoiceOptions: { type: Number, default: 6 },
  identityLocked: { type: Boolean, default: false },
  hasValidExam: { type: Boolean, default: false },
  examRequiredMessage: { type: String, default: '请选择考试' },
  uploadingImage: { type: Boolean, default: false },
  loadingAction: { type: String, default: '' },
  generatingRubric: { type: Boolean, default: false },
  errorText: { type: String, default: '' },
  successText: { type: String, default: '' },
  canPublish: { type: Boolean, default: false },
  publishStatusText: { type: String, default: '' },
  publishDisabledReason: { type: String, default: '' },
  answerTypeLabel: { type: Function, default: (value) => value },
  questionTypeLabel: { type: Function, default: (_examCode, value) => value },
  sectionLabel: { type: Function, default: (_examCode, value) => value },
  gradingRubricWarnings: { type: Array, default: () => [] },
  gradingRubricDebug: { type: Object, default: null },
  gradingRubricReviewWarnings: { type: Array, default: () => [] },
  togglePoint: { type: Function, required: true },
  ensureAnswerStillValid: { type: Function, required: true },
  addOption: { type: Function, required: true },
  removeOption: { type: Function, required: true },
  openStemImagePicker: { type: Function, required: true },
  openOptionImagePicker: { type: Function, required: true },
  handleStemImageSelected: { type: Function, required: true },
  rememberStemSelection: { type: Function, required: true },
  rememberAnalysisSelection: { type: Function, required: true },
  handleStemPaste: { type: Function, required: true },
  handleAnalysisPaste: { type: Function, required: true },
  handleOptionPaste: { type: Function, required: true },
  setStemImageInputRef: { type: Function, required: true },
  setStemTextareaRef: { type: Function, required: true },
  setAnalysisTextareaRef: { type: Function, required: true },
  generateGradingRubric: { type: Function, required: true },
  publishGradingRubricDraft: { type: Function, required: true },
  changeExam: { type: Function, required: true },
  runAction: { type: Function, required: true }
})

const subQuestionText = defineModel('subQuestionText', { type: String, default: '' })
const gradingRubric = defineModel('gradingRubric', { type: Object, default: () => ({}) })
const gradingRubricDraft = defineModel('gradingRubricDraft', { type: Object, default: () => ({}) })
const pointSearchQuery = defineModel('pointSearchQuery', { type: String, default: '' })
const focusSection = defineModel('focusSection', { type: String, default: '' })

const stemTextareaElement = ref(null)
const analysisTextareaElement = ref(null)
const optionTextareaRefs = ref({})
const pointPickerOpen = ref(false)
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
  props.setStemTextareaRef(element)
}

function bindAnalysisTextareaRef(element) {
  analysisTextareaElement.value = element
  props.setAnalysisTextareaRef(element)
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
  const currentValue = field === 'stem' ? props.form.stem : props.form.analysis
  const selection = {
    start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(currentValue || '').length,
    end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(currentValue || '').length
  }
  const result = applyMarkdownToolbarAction(currentValue, selection, action)

  if (field === 'stem') {
    props.form.stem = result.value
    focusTextarea(textarea, result.selectionStart, result.selectionEnd, props.rememberStemSelection)
    return
  }

  props.form.analysis = result.value
  focusTextarea(textarea, result.selectionStart, result.selectionEnd, props.rememberAnalysisSelection)
}

function applyToolbarToOption(option, action) {
  const textarea = optionTextareaRefs.value[option.key]
  const selection = {
    start: Number.isInteger(textarea?.selectionStart) ? textarea.selectionStart : String(option.text || '').length,
    end: Number.isInteger(textarea?.selectionEnd) ? textarea.selectionEnd : String(option.text || '').length
  }
  const result = applyMarkdownToolbarAction(option.text, selection, action)

  option.text = result.value
  props.ensureAnswerStillValid()
  focusTextarea(textarea, result.selectionStart, result.selectionEnd)
}

function openBodyImagePicker(field) {
  if (field === 'analysis') {
    props.rememberAnalysisSelection({ target: analysisTextareaElement.value })
  } else {
    props.rememberStemSelection({ target: stemTextareaElement.value })
  }
  props.openStemImagePicker()
}

function openOptionImage(option) {
  props.openOptionImagePicker(option, optionTextareaRefs.value[option.key])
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
</script>

<template>
  <section class="editor-shell" :class="{ 'focus-mode': isFocusMode }">
    <section class="editor-header">
      <div>
        <p class="kicker">Editor</p>
        <h2>编辑内容</h2>
        <p class="muted small">先录入，再手动生成预览；整个过程尽量保持输入流不中断。</p>
      </div>
    </section>

    <p v-if="!props.hasValidExam" class="exam-required-note">{{ props.examRequiredMessage }}</p>

    <div class="editor-body-fieldset">
      <div class="editor-content" :class="{ 'focus-mode': isFocusMode }">
        <section class="section surface">
          <div class="section-head">
            <div>
              <h3>基本信息</h3>
              <p class="section-copy">
                {{ props.identityLocked ? '当前草稿来自已存在题目，考试、年份和题号保持锁定。' : '新建题目时可先选择考试，再填写题号和内容。' }}
              </p>
            </div>
            <span v-if="props.identityLocked" class="section-badge">编号已锁定</span>
          </div>
          <div class="form-grid">
            <label class="field-exam">
              <span>考试</span>
              <select :value="props.form.examCode" :disabled="props.identityLocked" @change="props.changeExam">
                <option value="">{{ props.examRequiredMessage }}</option>
                <option v-for="option in props.examOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label class="field-year">
              <span>年份</span>
              <input v-model.number="props.form.year" type="number" min="2000" max="2100" :disabled="!props.hasValidExam" :readonly="props.identityLocked" />
            </label>
            <label class="field-question-id">
              <span>题号</span>
              <input v-model.number="props.form.questionId" type="number" min="1" :disabled="!props.hasValidExam" :readonly="props.identityLocked" />
            </label>
            <label class="field-section">
              <span>分册</span>
              <select v-model="props.form.section" :disabled="!props.hasValidExam">
                <option v-for="option in props.sectionOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label class="field-question-type">
              <span>题目类型</span>
              <select v-model="props.form.questionType" :disabled="!props.hasValidExam">
                <option v-for="option in props.questionTypeOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label class="field-answer-type">
              <span>作答方式</span>
              <select v-model="props.form.answerType" :disabled="!props.hasValidExam">
                <option v-for="option in props.answerTypeOptions" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </label>
            <label class="field-score">
              <span>分值</span>
              <input v-model.number="props.form.score" type="number" min="1" :disabled="!props.hasValidExam" />
            </label>
            <label class="full">
              <span>标题</span>
              <input v-model="props.form.title" type="text" placeholder="例如：时间复杂度 / 银行家算法 / AOE 网" :disabled="!props.hasValidExam" />
            </label>
            <label class="full">
              <span>结构摘要</span>
              <input
                :value="props.hasValidExam
                  ? `${props.sectionLabel(props.form.examCode, props.form.section)} / ${props.questionTypeLabel(props.form.examCode, props.form.questionType)} / ${props.answerTypeLabel(props.form.answerType)}`
                  : props.examRequiredMessage"
                type="text"
                readonly
              />
            </label>
          </div>
        </section>

        <fieldset class="editor-sections-fieldset" :disabled="!props.hasValidExam">
          <section
            v-show="!isFocusMode || isSectionFocused('stem')"
            class="section surface"
            :class="{ 'focus-surface': isSectionFocused('stem') }"
            data-section="stem"
          >
          <div class="section-head">
            <div>
              <h3>题干输入</h3>
              <p class="section-copy">先把题目主体写完整，再继续补选项、解析和知识点。</p>
            </div>
            <button type="button" class="ghost-btn focus-toggle-btn" @click="toggleFocusSection('stem')">
              {{ isSectionFocused('stem') ? '退出题干专注' : '专注编辑题干' }}
            </button>
          </div>

          <input
            :ref="props.setStemImageInputRef"
            class="sr-only"
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            @change="props.handleStemImageSelected"
          />

          <p class="muted small field-helper">
            素材会保存到对应题目的资源目录：
            <code>assets/question-assets/{{ props.form.examCode }}/{{ props.form.year }}/{{ props.form.questionId }}/</code>。
          </p>

          <div class="field-block">
            <div class="field-head">
              <span>题干</span>
              <div class="markdown-toolbar" aria-label="题干 Markdown 工具栏">
                <button
                  v-for="item in markdownActions"
                  :key="`stem-${item.key}`"
                  type="button"
                  class="toolbar-btn icon-btn"
                  :title="item.label"
                  :aria-label="item.label"
                  @click="applyToolbarToBody('stem', item.key)"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path v-for="(path, pathIndex) in item.paths" :key="`stem-${item.key}-${pathIndex}`" :d="path" />
                  </svg>
                </button>
                <button
                  type="button"
                  class="toolbar-btn accent icon-btn"
                  :disabled="props.uploadingImage"
                  :title="props.uploadingImage ? '图片上传中' : '插入图片'"
                  :aria-label="props.uploadingImage ? '图片上传中' : '插入图片'"
                  @click="openBodyImagePicker('stem')"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path v-for="(path, pathIndex) in imageActionPaths" :key="`stem-image-${pathIndex}`" :d="path" />
                  </svg>
                </button>
              </div>
            </div>
            <textarea
              :ref="bindStemTextareaRef"
              v-model="props.form.stem"
              :class="['stem-textarea', { 'focus-textarea': isSectionFocused('stem'), 'textarea-empty': isBlankField(props.form.stem) }]"
              :rows="isBlankField(props.form.stem) ? 4 : 10"
              placeholder="请输入题干"
              @focus="props.rememberStemSelection"
              @click="props.rememberStemSelection"
              @keyup="props.rememberStemSelection"
              @paste="props.handleStemPaste"
              @select="props.rememberStemSelection"
            ></textarea>
          </div>
          </section>

          <section v-show="!isFocusMode" class="section surface" data-section="options">
          <div class="section-head">
            <div>
              <h3>{{ props.isChoice ? '选项与答案' : '主观题结构' }}</h3>
              <p class="section-copy">{{ props.isChoice ? '答案直接绑定在选项卡上，审题时不需要再对照额外下拉框。' : '默认由 AI 根据完整题干自动识别小问。' }}</p>
            </div>
            <button v-if="props.isChoice" type="button" class="ghost-btn" :disabled="props.options.length >= props.maxChoiceOptions" @click="props.addOption">
              添加选项
            </button>
          </div>

          <template v-if="props.isChoice">
            <div class="option-grid">
              <article v-for="(option, index) in props.options" :key="option.key" class="option-card" :class="{ correct: props.form.answer === option.key }">
                <div class="option-card-head">
                  <div>
                    <strong>选项 {{ option.key }}</strong>
                    <p class="muted small">{{ props.form.answer === option.key ? '✓ 正确答案' : '可直接设为正确答案' }}</p>
                  </div>
                  <div class="option-card-actions">
                    <label class="answer-toggle">
                      <input v-model="props.form.answer" type="radio" name="correct-answer" :value="option.key" />
                      <span>{{ props.form.answer === option.key ? '已选中' : '设为正确' }}</span>
                    </label>
                    <button type="button" class="link-btn" :disabled="props.options.length <= 2" @click="props.removeOption(index)">删除</button>
                  </div>
                </div>

                <div class="markdown-toolbar mini" aria-label="选项 Markdown 工具栏">
                  <button
                    v-for="item in markdownActions"
                    :key="`${option.key}-${item.key}`"
                    type="button"
                    class="toolbar-btn icon-btn"
                    :title="item.label"
                    :aria-label="item.label"
                    @click="applyToolbarToOption(option, item.key)"
                  >
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path v-for="(path, pathIndex) in item.paths" :key="`${option.key}-${item.key}-${pathIndex}`" :d="path" />
                    </svg>
                  </button>
                  <button
                    type="button"
                    class="toolbar-btn accent icon-btn"
                    :disabled="props.uploadingImage"
                    :title="props.uploadingImage ? '图片上传中' : '插入图片'"
                    :aria-label="props.uploadingImage ? '图片上传中' : '插入图片'"
                    @click="openOptionImage(option)"
                  >
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path v-for="(path, pathIndex) in imageActionPaths" :key="`${option.key}-image-${pathIndex}`" :d="path" />
                    </svg>
                  </button>
                </div>

                <textarea
                  :ref="(element) => setOptionTextareaRef(option.key, element)"
                  v-model="option.text"
                  :class="{ 'textarea-empty': isBlankField(option.text) }"
                  :rows="isBlankField(option.text) ? 2 : 4"
                  :placeholder="`请输入选项 ${option.key}`"
                  @input="props.ensureAnswerStillValid"
                  @paste="props.handleOptionPaste(option, $event)"
                ></textarea>
              </article>
            </div>
          </template>

          <template v-else>
            <details class="manual-subquestions">
              <summary>高级编辑：手动微调题目小问</summary>
              <label class="full">
                <span>主观题小问（可选，每行一条）</span>
                <textarea
                  v-model="subQuestionText"
                  :class="{ 'textarea-empty': isBlankField(subQuestionText) }"
                  :rows="isBlankField(subQuestionText) ? 3 : 5"
                  placeholder="通常无需预先填写。AI 生成评分依据时会根据完整题干自动拆出全部小问；这里只用于生成后人工微调。"
                ></textarea>
              </label>
            </details>
            <SubjectiveGradingRubricPanel
              v-model:grading-rubric="gradingRubric"
              v-model:grading-rubric-draft="gradingRubricDraft"
              :question-type="props.form.questionType"
              :generating="props.generatingRubric"
              :debug-data="props.gradingRubricDebug"
              :warnings="props.gradingRubricWarnings"
              :review-warnings="props.gradingRubricReviewWarnings"
              :generate-rubric="props.generateGradingRubric"
              :publish-draft="props.publishGradingRubricDraft"
            />
          </template>
        </section>
          <section
            v-show="!isFocusMode || isSectionFocused('analysis')"
            class="section surface"
            :class="{ 'focus-surface': isSectionFocused('analysis') }"
            data-section="analysis"
          >
          <div class="section-head">
            <div>
              <h3>解析</h3>
              <p class="section-copy">解析作为单独一步补充，方便和题干、选项分开思考与校对。</p>
            </div>
            <button type="button" class="ghost-btn focus-toggle-btn" @click="toggleFocusSection('analysis')">
              {{ isSectionFocused('analysis') ? '退出解析专注' : '专注编辑解析' }}
            </button>
          </div>

          <div class="field-block">
            <div class="field-head">
              <span>解析</span>
              <div class="markdown-toolbar" aria-label="解析 Markdown 工具栏">
                <button
                  v-for="item in markdownActions"
                  :key="`analysis-${item.key}`"
                  type="button"
                  class="toolbar-btn icon-btn"
                  :title="item.label"
                  :aria-label="item.label"
                  @click="applyToolbarToBody('analysis', item.key)"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path v-for="(path, pathIndex) in item.paths" :key="`analysis-${item.key}-${pathIndex}`" :d="path" />
                  </svg>
                </button>
                <button
                  type="button"
                  class="toolbar-btn accent icon-btn"
                  :disabled="props.uploadingImage"
                  :title="props.uploadingImage ? '图片上传中' : '插入图片'"
                  :aria-label="props.uploadingImage ? '图片上传中' : '插入图片'"
                  @click="openBodyImagePicker('analysis')"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path v-for="(path, pathIndex) in imageActionPaths" :key="`analysis-image-${pathIndex}`" :d="path" />
                  </svg>
                </button>
              </div>
            </div>
            <textarea
              :ref="bindAnalysisTextareaRef"
              v-model="props.form.analysis"
              :class="['analysis-textarea', { 'focus-textarea': isSectionFocused('analysis'), 'textarea-empty': isBlankField(props.form.analysis) }]"
              :rows="isBlankField(props.form.analysis) ? 4 : 8"
              placeholder="请输入解析内容"
              @focus="props.rememberAnalysisSelection"
              @click="props.rememberAnalysisSelection"
              @keyup="props.rememberAnalysisSelection"
              @paste="props.handleAnalysisPaste"
              @select="props.rememberAnalysisSelection"
            ></textarea>
          </div>
          </section>

          <section v-show="!isFocusMode" class="section surface" data-section="points">
          <div class="section-head">
            <div>
              <h3>知识点</h3>
              <p class="section-copy">最后补上知识点标签，优先用搜索多选；只有特殊场景再手动输入编号。</p>
            </div>
          </div>

          <div class="point-field">
            <label class="full">
              <span>搜索知识点</span>
              <input
                v-model="pointSearchQuery"
                type="text"
                placeholder="搜索知识点编号或名称"
                @focus="pointPickerOpen = true"
                @blur="handlePointPickerBlur"
              />
            </label>

            <div v-if="props.selectedPointEntries.length" class="tag-list">
              <button
                v-for="point in props.selectedPointEntries"
                :key="point.id"
                type="button"
                class="tag-chip"
                @click="props.togglePoint(point.id)"
              >
                <strong>{{ point.id }}</strong>
                <span>{{ point.name }}</span>
              </button>
            </div>
            <p v-else class="muted small">尚未选择知识点，可通过搜索快速添加。</p>

            <div v-if="pointPickerOpen || pointSearchQuery" class="point-results">
              <button
                v-for="point in props.filteredPointSuggestions"
                :key="point.id"
                type="button"
                class="point-result"
                :class="{ active: props.pointIds.includes(point.id) }"
                @mousedown.prevent
                @click="props.togglePoint(point.id)"
              >
                <strong>{{ point.id }}</strong>
                <span>{{ point.name }}</span>
                <small>{{ point.chapterName }}</small>
              </button>
              <p v-if="!props.filteredPointSuggestions.length" class="empty-results">没有匹配的知识点，请尝试更短的编号或关键词。</p>
            </div>

            <details class="manual-points">
              <summary>高级方式：手动输入知识点编号</summary>
              <label class="full">
                <span>知识点编号</span>
                <textarea v-model="props.form.pointIdsText" :class="{ 'textarea-empty': isBlankField(props.form.pointIdsText) }" rows="2" placeholder="例如：DS-1-1, DS-5-5"></textarea>
              </label>
            </details>
          </div>
          </section>
        </fieldset>
      </div>

      <div class="toolbar-shell">
        <fieldset class="toolbar-fieldset" :disabled="!props.hasValidExam">
          <div class="toolbar">
            <div class="toolbar-meta">
              <div class="toolbar-meta-top">
                <span class="toolbar-badge">保存与发布</span>
                <label class="checkbox-row">
                  <input v-model="props.form.overwrite" type="checkbox" />
                  <span>覆盖同名源文件</span>
                </label>
              </div>
              <p v-if="props.errorText" class="dock-feedback error">{{ props.errorText }}</p>
              <p v-else-if="props.successText" class="dock-feedback success">{{ props.successText }}</p>
              <p v-else class="dock-feedback" :class="props.canPublish ? 'ready' : 'muted'">{{ props.publishStatusText }}</p>
            </div>
            <div class="toolbar-actions">
              <button type="button" class="ghost-btn strong" :disabled="props.loadingAction !== ''" @click="props.runAction('save')">
                {{ props.loadingAction === 'save' ? '保存中...' : '保存源文件' }}
              </button>
              <button
                type="button"
                class="primary-btn"
                :disabled="props.loadingAction !== '' || !props.canPublish"
                :title="props.publishDisabledReason"
                @click="props.runAction('publish')"
              >
                {{ props.loadingAction === 'publish' ? '发布中...' : '发布到题库' }}
              </button>
            </div>
          </div>
        </fieldset>
      </div>
    </div>
  </section>
</template>

<style scoped>
.editor-shell{height:100%;min-height:0;display:flex;flex-direction:column;gap:20px}
.editor-shell.focus-mode{gap:16px}
.editor-body-fieldset{flex:1 1 auto;min-height:0;border:none;padding:0;margin:0;display:grid;grid-template-rows:minmax(0,1fr) auto;overflow:hidden}
.editor-sections-fieldset,.toolbar-fieldset{min-width:0;border:none;padding:0;margin:0}
.editor-sections-fieldset{display:grid;gap:20px;align-content:start}
.editor-sections-fieldset:disabled,.toolbar-fieldset:disabled{opacity:1}
.exam-required-note{margin:0;padding:12px 14px;border-radius:16px;background:#fff7ed;color:#c2410c;font-size:13px;font-weight:700}
.editor-header{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
.editor-content{min-height:0;overflow-y:auto;padding-right:6px;padding-bottom:6px;display:grid;gap:20px;align-content:start;scrollbar-gutter:stable}
.editor-content.focus-mode{gap:16px}
.editor-content.focus-mode .editor-sections-fieldset{gap:16px}
.editor-header h2{margin:0}.kicker{margin:0 0 6px;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:#2563eb}
.muted,.small,.section-copy{color:#64748b}.small{font-size:13px}
.surface{padding:24px;border:1px solid rgba(148,163,184,.16);border-radius:24px;background:rgba(255,255,255,.78)}
.surface.focus-surface{border-color:#93c5fd;box-shadow:0 18px 34px rgba(37,99,235,.12);background:rgba(255,255,255,.96)}
.section-head,.field-head,.option-card-head,.option-card-actions,.toolbar,.toolbar-actions{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
.section-head{margin-bottom:18px}.section-head h3{margin:0;font-size:18px;font-weight:700;color:#334155}.section-copy{margin:6px 0 0;font-size:13px;line-height:1.65}.section-badge{display:inline-flex;align-items:center;border-radius:999px;padding:8px 12px;background:#eff6ff;color:#1d4ed8;font-size:12px;font-weight:800}
.form-grid,.option-grid{display:grid;gap:16px 18px}.form-grid{grid-template-columns:repeat(12,minmax(0,1fr));align-items:end}.option-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.full{grid-column:1/-1}
.field-exam,.field-section,.field-question-type,.field-answer-type{grid-column:span 4}.field-year,.field-question-id,.field-score{grid-column:span 2}
label{display:grid;gap:8px}label>span{font-size:14px;font-weight:700;line-height:1.35;color:#0f172a}.field-block{display:grid;gap:12px;padding:16px;border:1px solid rgba(148,163,184,.14);border-radius:22px;background:#fbfdff;transition:border-color .18s ease,box-shadow .18s ease,background .18s ease}.field-block+.field-block{margin-top:18px}.field-block:hover,.field-block:focus-within{border-color:#bfdbfe;box-shadow:0 16px 28px rgba(37,99,235,.08);background:#fff}
input,select,textarea{width:100%;min-height:46px;border:1px solid #dbe3ee;border-radius:16px;background:#fff;color:#0f172a;font:inherit;padding:11px 14px;transition:border-color .2s ease,box-shadow .2s ease}textarea{resize:vertical;min-height:120px;padding-top:12px;padding-bottom:12px}input:focus,select:focus,textarea:focus{outline:none;border-color:#60a5fa;box-shadow:0 0 0 4px rgba(96,165,250,.15)}input:read-only{background:#f8fafc;color:#64748b}
.textarea-empty{min-height:88px}
.stem-textarea{min-height:clamp(260px,36vh,460px)}
.stem-textarea.textarea-empty{min-height:clamp(148px,20vh,220px)}
.analysis-textarea{min-height:clamp(220px,28vh,360px)}
.analysis-textarea.textarea-empty{min-height:clamp(132px,18vh,200px)}
.focus-textarea{min-height:clamp(420px,62vh,760px)}
.focus-textarea.textarea-empty{min-height:clamp(220px,34vh,360px)}
.ghost-btn,.primary-btn,.link-btn,.toolbar-btn,.tag-chip,.point-result{cursor:pointer;transition:all .18s ease}.ghost-btn,.primary-btn{border-radius:999px;padding:10px 16px;font-size:13px;font-weight:800}.ghost-btn{border:1px solid #dbe3ee;background:#fff;color:#334155}.ghost-btn.strong{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.primary-btn{border:1px solid #2563eb;background:linear-gradient(180deg,#2563eb 0%,#1d4ed8 100%);color:#fff;box-shadow:0 12px 24px rgba(37,99,235,.22)}.ghost-btn:hover,.primary-btn:hover,.toolbar-btn:hover,.tag-chip:hover,.point-result:hover{transform:translateY(-1px)}.ghost-btn:disabled,.primary-btn:disabled,.link-btn:disabled,.toolbar-btn:disabled{opacity:.6;cursor:not-allowed;transform:none;box-shadow:none}
.focus-toggle-btn{white-space:nowrap}
.point-field{display:grid;gap:12px}.tag-list{display:flex;flex-wrap:wrap;gap:10px}.tag-chip{display:inline-flex;align-items:center;gap:8px;border:1px solid #bfdbfe;border-radius:999px;background:#eff6ff;color:#1d4ed8;padding:9px 12px;font-size:13px}.tag-chip strong{font-size:12px}.point-results{display:grid;gap:8px;padding:12px;border:1px solid #dbe3ee;border-radius:18px;background:#fff;align-content:start}.point-result{text-align:left;display:grid;gap:4px;padding:12px 14px;border:1px solid transparent;border-radius:16px;background:#f8fafc}.point-result strong{color:#0f172a}.point-result span{color:#334155}.point-result small{color:#64748b}.point-result.active{border-color:#93c5fd;background:#eff6ff}.empty-results{margin:0;color:#64748b;font-size:13px}
.manual-points,.manual-subquestions{display:grid;gap:10px;border:1px dashed #dbe3ee;border-radius:18px;background:#fcfdff;padding:14px}.manual-points summary,.manual-subquestions summary{cursor:pointer;font-weight:800;color:#334155}
.option-card{display:grid;gap:14px;padding:18px;border:1px solid rgba(148,163,184,.18);border-radius:22px;background:#fbfdff;transition:border-color .18s ease,box-shadow .18s ease,background .18s ease}.option-card:hover,.option-card:focus-within{border-color:#bfdbfe;box-shadow:0 16px 28px rgba(37,99,235,.08);background:#fff}.option-card.correct{border-color:#86efac;background:#f0fdf4;box-shadow:0 10px 22px rgba(34,197,94,.08)}.option-card-actions{align-items:center}.answer-toggle{display:inline-flex;align-items:center;gap:8px;border-radius:999px;background:#fff;padding:7px 12px;border:1px solid #dbe3ee;font-size:12px;font-weight:700;color:#334155}.answer-toggle input{width:auto;margin:0}.link-btn{border:none;background:transparent;color:#2563eb;font-size:12px;font-weight:700}
.field-head{align-items:center}.field-head span{font-size:15px;font-weight:700;color:#334155}.markdown-toolbar{display:flex;gap:8px;flex-wrap:wrap;opacity:.3;pointer-events:none;transform:translateY(4px);transition:opacity .18s ease,transform .18s ease}.field-block:hover .markdown-toolbar,.field-block:focus-within .markdown-toolbar,.option-card:hover .markdown-toolbar,.option-card:focus-within .markdown-toolbar{opacity:1;pointer-events:auto;transform:none}.markdown-toolbar.mini{gap:6px}.toolbar-btn{border:1px solid #dbe3ee;border-radius:14px;background:#fff;color:#334155;padding:0;font-size:12px;font-weight:700}.toolbar-btn:hover,.toolbar-btn:focus-visible{border-color:#93c5fd;background:#eff6ff;color:#1d4ed8}.toolbar-btn:focus-visible{outline:none;box-shadow:0 0 0 4px rgba(96,165,250,.16)}.toolbar-btn.accent{border-color:#bfdbfe;background:#eff6ff;color:#1d4ed8}.icon-btn{width:40px;height:40px;display:inline-flex;align-items:center;justify-content:center}.icon-btn svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.85;stroke-linecap:round;stroke-linejoin:round}
.field-helper{margin:0}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.editor-content::-webkit-scrollbar{width:10px}.editor-content::-webkit-scrollbar-track{background:transparent}.editor-content::-webkit-scrollbar-thumb{border:2px solid transparent;border-radius:999px;background:rgba(148,163,184,.38);background-clip:padding-box}
.toolbar-shell{position:static;padding-top:0}
.toolbar{padding:14px 16px;border:1px solid rgba(148,163,184,.18);border-radius:24px;background:rgba(255,255,255,.94);backdrop-filter:blur(14px);box-shadow:0 16px 36px rgba(15,23,42,.14);align-items:center}
.toolbar-meta{display:grid;gap:8px;min-width:0}.toolbar-meta-top{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.toolbar-badge{display:inline-flex;align-items:center;border-radius:999px;padding:7px 12px;background:#dbeafe;color:#1d4ed8;font-size:12px;font-weight:800;letter-spacing:.04em}.toolbar-actions{align-items:center;flex-wrap:wrap;justify-content:flex-end}.checkbox-row{display:inline-flex;align-items:center;gap:8px;font-size:13px;font-weight:700;color:#334155}.checkbox-row input{width:auto;margin:0}.dock-feedback{margin:0;font-size:13px;line-height:1.5}.dock-feedback.error{color:#b91c1c}.dock-feedback.success,.dock-feedback.ready{color:#166534}
@media (max-width:1080px){.form-grid{grid-template-columns:repeat(6,minmax(0,1fr))}.field-exam,.field-section,.field-question-type,.field-answer-type{grid-column:span 3}.field-year,.field-question-id,.field-score{grid-column:span 3}.option-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (min-width:1281px){textarea{min-height:160px}.textarea-empty{min-height:96px}.stem-textarea{min-height:clamp(440px,56vh,720px)}.stem-textarea.textarea-empty{min-height:clamp(176px,22vh,260px)}.analysis-textarea{min-height:clamp(340px,42vh,560px)}.analysis-textarea.textarea-empty{min-height:clamp(160px,20vh,240px)}.focus-textarea{min-height:clamp(620px,78vh,980px)}.focus-textarea.textarea-empty{min-height:clamp(280px,38vh,420px)}.option-card textarea,.manual-points textarea,.manual-subquestions textarea{min-height:200px}.option-card textarea.textarea-empty,.manual-points textarea.textarea-empty,.manual-subquestions textarea.textarea-empty{min-height:104px}}
@media (max-width:860px){.editor-shell{height:auto;min-height:unset}.editor-body-fieldset{flex:none;min-height:unset;overflow:visible}.editor-content{min-height:unset;overflow:visible;padding-right:0;padding-bottom:0}.editor-header,.section-head,.field-head,.option-card-head,.option-card-actions,.toolbar,.toolbar-actions{flex-direction:column;align-items:flex-start}.form-grid,.option-grid{grid-template-columns:1fr}.markdown-toolbar{opacity:1;pointer-events:auto;transform:none}.toolbar{padding:14px}}
</style>
