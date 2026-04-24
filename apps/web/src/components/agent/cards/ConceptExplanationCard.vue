<script setup>
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import MarkdownPart from '../parts/MarkdownPart.vue'

const props = defineProps({
  card: {
    type: Object,
    required: true
  },
  submitAction: {
    type: Function,
    default: null
  }
})

const liked = ref(false)
const explanationRef = ref(null)
const annotations = ref([])
const userAppend = ref('')
const pendingAnnotation = ref(null)
let highlightFrame = 0

const payload = computed(() => props.card?.payload || {})
const annotationStorageKey = computed(() => {
  const cardType = String(props.card?.card_type || 'concept_explanation_card').trim()
  const cardId = String(props.card?.card_id || '').trim()
  if (!cardType || !cardId) return ''
  return `agent:card-annotations:${cardType}:${cardId}`
})
const actions = computed(() => Array.isArray(props.card?.actions) ? props.card.actions : [])
const helpfulAction = computed(() => actions.value.find((action) => action?.action_id === 'mark_helpful'))
const practiceAction = computed(() => actions.value.find((action) => action?.action_id === 'practice_with_concept'))
const explanationText = computed(() => String(payload.value.explanation_md || ''))
const pointTitle = computed(() => String(payload.value.point_name || payload.value.point_id || '概念讲解'))
const subjectLabel = computed(() => String(payload.value.subject || ''))
const chapterLabel = computed(() => String(payload.value.chapter || ''))
const isInTodayPlan = computed(() => Boolean(payload.value.in_today_plan))
const isShared = computed(() => Boolean(payload.value.is_shared))
const alignmentLabel = computed(() => {
  const labels = {
    pending: '待记录',
    aligned: '计划内',
    ad_hoc_nearby: '临近计划',
    ad_hoc_far: '临时学习'
  }
  return labels[String(payload.value.alignment || '')] || '概念学习'
})
const practiceDisabledReason = computed(() => {
  return String(practiceAction.value?.disabled_reason || 'Slice 10 上线后启用')
})

function toggleHelpful() {
  liked.value = !liked.value
}

function safeStorage() {
  return typeof localStorage === 'undefined' ? null : localStorage
}

function emptyAnnotationState() {
  return {
    user_annotations: [],
    user_append: '',
    updatedAt: ''
  }
}

function normalizeAnnotationState(value) {
  if (!value || typeof value !== 'object') return emptyAnnotationState()
  const userAnnotations = Array.isArray(value.user_annotations)
    ? value.user_annotations
        .filter((item) => item && typeof item === 'object' && String(item.quote || '').trim())
        .map((item) => ({
          id: String(item.id || nextAnnotationId()),
          range: item.range && typeof item.range === 'object' ? item.range : null,
          quote: String(item.quote || '').trim(),
          comment: String(item.comment || ''),
          created_at: String(item.created_at || new Date().toISOString())
        }))
    : []
  return {
    user_annotations: userAnnotations,
    user_append: String(value.user_append || ''),
    updatedAt: String(value.updatedAt || '')
  }
}

function readAnnotationState() {
  const storage = safeStorage()
  const key = annotationStorageKey.value
  if (!storage || !key) return emptyAnnotationState()
  const raw = storage.getItem(key)
  if (!raw) return emptyAnnotationState()
  try {
    return normalizeAnnotationState(JSON.parse(raw))
  } catch {
    storage.removeItem(key)
    return emptyAnnotationState()
  }
}

function writeAnnotationState() {
  const storage = safeStorage()
  const key = annotationStorageKey.value
  if (!storage || !key) return
  const value = {
    user_annotations: annotations.value,
    user_append: userAppend.value,
    updatedAt: new Date().toISOString()
  }
  storage.setItem(key, JSON.stringify(value))
}

function loadAnnotationState() {
  const state = readAnnotationState()
  annotations.value = state.user_annotations
  userAppend.value = state.user_append
  pendingAnnotation.value = null
  scheduleApplyHighlights()
}

function nextAnnotationId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `annotation-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function captureAnnotationSelection() {
  const root = explanationRef.value
  const selection = typeof window !== 'undefined' ? window.getSelection() : null
  if (!root || !selection || selection.isCollapsed || selection.rangeCount === 0) return
  const range = selection.getRangeAt(0)
  if (!root.contains(range.commonAncestorContainer)) return
  const quote = String(selection.toString() || '').replace(/\s+/g, ' ').trim()
  if (!quote) return
  const start = explanationText.value.indexOf(quote)
  pendingAnnotation.value = {
    quote,
    range: start >= 0 ? { start, end: start + quote.length } : null,
    comment: ''
  }
}

function savePendingAnnotation() {
  if (!pendingAnnotation.value?.quote) return
  annotations.value = [
    ...annotations.value,
    {
      id: nextAnnotationId(),
      range: pendingAnnotation.value.range,
      quote: pendingAnnotation.value.quote,
      comment: String(pendingAnnotation.value.comment || ''),
      created_at: new Date().toISOString()
    }
  ]
  pendingAnnotation.value = null
  writeAnnotationState()
  void nextTick(applyHighlights)
  scheduleApplyHighlights()
}

function cancelPendingAnnotation() {
  pendingAnnotation.value = null
}

function onAppendInput() {
  writeAnnotationState()
}

function unwrapExistingHighlights(root) {
  root.querySelectorAll('mark.user-annotation-highlight').forEach((mark) => {
    const text = document.createTextNode(mark.textContent || '')
    mark.replaceWith(text)
    text.parentNode?.normalize?.()
  })
}

function applyQuoteHighlight(root, annotation) {
  const quote = String(annotation?.quote || '').trim()
  if (!quote) return false
  const walker = document.createTreeWalker(root, 4)
  let node = walker.nextNode()
  while (node) {
    const text = String(node.nodeValue || '')
    const index = text.indexOf(quote)
    if (index >= 0) {
      const parent = node.parentNode
      if (!parent) return false
      const before = text.slice(0, index)
      const after = text.slice(index + quote.length)
      if (before) parent.insertBefore(document.createTextNode(before), node)
      const mark = document.createElement('mark')
      mark.className = 'user-annotation-highlight'
      mark.dataset.annotationId = String(annotation.id || '')
      mark.textContent = quote
      parent.insertBefore(mark, node)
      if (after) parent.insertBefore(document.createTextNode(after), node)
      parent.removeChild(node)
      return true
    }
    node = walker.nextNode()
  }
  return false
}

function applyHighlights() {
  const root = explanationRef.value
  if (!root) return
  const markdown = root.querySelector('.markdown-part')
  if (!markdown) return
  unwrapExistingHighlights(markdown)
  annotations.value.forEach((annotation) => {
    applyQuoteHighlight(markdown, annotation)
  })
}

function scheduleApplyHighlights() {
  if (typeof window === 'undefined') return
  if (highlightFrame) {
    const cancelFrame = window.cancelAnimationFrame || window.clearTimeout
    cancelFrame(highlightFrame)
  }
  const requestFrame = window.requestAnimationFrame || ((callback) => window.setTimeout(callback, 0))
  highlightFrame = requestFrame(() => {
    highlightFrame = 0
    applyHighlights()
  })
}

watch(annotationStorageKey, loadAnnotationState, { immediate: true })
watch(explanationText, () => {
  void nextTick(scheduleApplyHighlights)
})
watch(annotations, scheduleApplyHighlights, { deep: true })

onBeforeUnmount(() => {
  if (highlightFrame) {
    const cancelFrame = window.cancelAnimationFrame || window.clearTimeout
    cancelFrame(highlightFrame)
    highlightFrame = 0
  }
})
</script>

<template>
  <article class="concept-explanation-card" :data-liked="liked ? 'true' : 'false'">
    <header class="card-head">
      <div class="title-block">
        <p class="card-kicker">Concept explanation</p>
        <h3>{{ pointTitle }}</h3>
        <p class="meta-line">
          <span v-if="subjectLabel">{{ subjectLabel }}</span>
          <span v-if="chapterLabel">{{ chapterLabel }}</span>
        </p>
      </div>
      <div class="badge-group">
        <span v-if="isShared" class="state-badge tone-shared">通用版</span>
        <span class="state-badge">{{ alignmentLabel }}</span>
        <span v-if="isInTodayPlan" class="state-badge tone-plan">今日计划</span>
      </div>
    </header>

    <section
      ref="explanationRef"
      class="explanation-body"
      @mouseup="captureAnnotationSelection"
      @keyup="captureAnnotationSelection"
    >
      <MarkdownPart :text="explanationText" />
    </section>

    <section v-if="pendingAnnotation" class="annotation-editor">
      <p class="annotation-quote">“{{ pendingAnnotation.quote }}”</p>
      <textarea
        v-model="pendingAnnotation.comment"
        rows="2"
        maxlength="500"
        placeholder="写一句批注"
        aria-label="批注内容"
      />
      <div class="annotation-actions">
        <button type="button" class="secondary-btn" @click="cancelPendingAnnotation">取消</button>
        <button type="button" class="primary-btn compact" @click="savePendingAnnotation">保存批注</button>
      </div>
    </section>

    <section class="annotation-panel">
      <header class="annotation-panel-head">
        <h4>我的批注</h4>
        <span>{{ annotations.length }}</span>
      </header>
      <ul v-if="annotations.length" class="annotation-list">
        <li v-for="annotation in annotations" :key="annotation.id">
          <mark>{{ annotation.quote }}</mark>
          <p v-if="annotation.comment">{{ annotation.comment }}</p>
        </li>
      </ul>
      <p v-else class="annotation-empty">暂无批注</p>

      <label class="append-editor">
        <span>我的补充</span>
        <textarea
          v-model="userAppend"
          rows="3"
          maxlength="1600"
          placeholder="补充你自己的理解"
          @input="onAppendInput"
        />
      </label>
    </section>

    <footer class="card-foot">
      <button
        v-if="helpfulAction"
        type="button"
        class="secondary-btn"
        :aria-pressed="liked ? 'true' : 'false'"
        @click="toggleHelpful"
      >
        {{ liked ? '已标记有帮助' : (helpfulAction.label || '有帮助') }}
      </button>
      <button
        v-if="practiceAction"
        type="button"
        class="primary-btn"
        disabled
        :title="practiceDisabledReason"
      >
        {{ practiceAction.label || '刷 3 题巩固' }}
      </button>
    </footer>
  </article>
</template>

<style scoped>
.concept-explanation-card {
  display: grid;
  gap: 0.8rem;
  padding: 0.95rem;
  border: 1px solid color-mix(in srgb, var(--agent-video) 18%, var(--agent-line));
  border-left: 3px solid var(--agent-video);
  border-radius: var(--agent-radius-md);
  background: var(--agent-white);
  color: var(--agent-ink);
  box-shadow: var(--agent-shadow-card);
}

.card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
}

.title-block {
  min-width: 0;
}

.card-kicker {
  margin: 0;
  color: var(--agent-video);
  font-family: var(--agent-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.card-head h3 {
  margin: 0.12rem 0 0;
  color: var(--agent-ink);
  font-family: var(--agent-font-display);
  font-size: 1.04rem;
  line-height: 1.35;
}

.meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem 0.55rem;
  margin: 0.28rem 0 0;
  color: var(--agent-ink-3);
  font-size: 0.82rem;
}

.badge-group {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.4rem;
}

.explanation-body {
  min-width: 0;
}

.explanation-body :deep(.user-annotation-highlight) {
  padding: 0.08rem 0.16rem;
  border-radius: 4px;
  background: #fef3c7;
  color: inherit;
}

.annotation-editor,
.annotation-panel {
  display: grid;
  gap: 0.55rem;
  padding: 0.72rem;
  border: 1px solid var(--agent-line);
  border-radius: var(--agent-radius-sm);
  background: var(--agent-paper);
}

.annotation-quote {
  margin: 0;
  color: var(--agent-ink);
  font-size: 0.84rem;
  line-height: 1.5;
}

.annotation-editor textarea,
.append-editor textarea {
  width: 100%;
  resize: vertical;
  border: 1px solid var(--agent-line);
  border-radius: 8px;
  padding: 0.55rem 0.65rem;
  background: var(--agent-white);
  color: var(--agent-ink);
  font: inherit;
  line-height: 1.45;
}

.annotation-editor textarea:focus,
.append-editor textarea:focus {
  outline: none;
  border-color: var(--agent-video);
  box-shadow: 0 0 0 3px rgba(29, 158, 117, 0.1);
}

.annotation-actions,
.annotation-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.55rem;
}

.annotation-panel-head h4 {
  margin: 0;
  color: var(--agent-ink);
  font-size: 0.9rem;
}

.annotation-panel-head span {
  color: var(--agent-ink-3);
  font-family: var(--agent-font-mono);
  font-size: 0.78rem;
  font-weight: 800;
}

.annotation-list {
  display: grid;
  gap: 0.45rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.annotation-list li {
  display: grid;
  gap: 0.25rem;
  padding: 0.55rem 0.6rem;
  border: 1px solid var(--agent-line);
  border-radius: 8px;
  background: var(--agent-white);
}

.annotation-list mark {
  width: fit-content;
  padding: 0.04rem 0.16rem;
  border-radius: 4px;
  background: #fef3c7;
  color: var(--agent-ink);
  font-size: 0.82rem;
  line-height: 1.45;
}

.annotation-list p,
.annotation-empty {
  margin: 0;
  color: var(--agent-ink-3);
  font-size: 0.82rem;
  line-height: 1.45;
}

.append-editor {
  display: grid;
  gap: 0.35rem;
}

.append-editor span {
  color: var(--agent-ink);
  font-size: 0.84rem;
  font-weight: 800;
}

.state-badge {
  display: inline-flex;
  align-items: center;
  min-height: 1.75rem;
  padding: 0 0.62rem;
  border-radius: 999px;
  background: var(--agent-video-bg);
  color: var(--agent-video);
  font-size: 0.8rem;
  font-weight: 800;
  white-space: nowrap;
}

.state-badge.tone-plan {
  background: var(--agent-plan-bg);
  color: var(--agent-plan);
}

.state-badge.tone-shared {
  background: var(--agent-paper);
  color: var(--agent-ink-3);
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.primary-btn,
.secondary-btn {
  min-height: 2.45rem;
  padding: 0 0.95rem;
  border-radius: 999px;
  font-size: 0.9rem;
  font-weight: 700;
}

.primary-btn.compact {
  min-height: 2.2rem;
  padding: 0 0.78rem;
  font-size: 0.82rem;
}

.primary-btn {
  border: 1px solid rgba(29, 158, 117, 0.22);
  background: var(--agent-video);
  color: var(--agent-white);
}

.secondary-btn {
  border: 1px solid var(--agent-line);
  background: var(--agent-white);
  color: var(--agent-ink-2);
  cursor: pointer;
}

.secondary-btn[aria-pressed='true'] {
  border-color: rgba(29, 158, 117, 0.28);
  background: var(--agent-video-bg);
  color: var(--agent-video);
}

.primary-btn:disabled {
  cursor: not-allowed;
  opacity: 0.52;
}

@media (max-width: 720px) {
  .card-head {
    display: grid;
  }

  .badge-group {
    justify-content: flex-start;
  }
}
</style>
