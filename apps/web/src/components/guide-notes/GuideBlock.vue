<script setup>
import { computed, ref } from 'vue'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import { applyAnnotationsToHtml } from '../../notes/applyAnnotationsToHtml'
import GuideBlockEditor from './GuideBlockEditor.vue'

const props = defineProps({
  item: {
    type: Object,
    required: true
  },
  annotations: {
    type: Array,
    default: () => []
  },
  isEditing: {
    type: Boolean,
    default: false
  },
  canEdit: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits([
  'request-edit',
  'request-insert',
  'request-hide',
  'request-restore-hidden',
  'request-restore-official',
  'request-trash',
  'request-highlight',
  'save',
  'cancel-edit'
])

const { renderMarkdown } = useMarkdownRuntime()

const isForkOrInsert = computed(() => {
  if (!props.item.userBlock) return false
  return ['fork', 'insert'].includes(props.item.userBlock.kind)
})

const displayHtml = computed(() => {
  if (props.item.kind === 'hidden-placeholder') return ''
  const markdown = props.item.displayMarkdown || ''
  const html = renderMarkdown(markdown)
  const blockAnnotations = props.annotations.filter(
    (ann) => ann.blockId === props.item.blockId
  )
  return applyAnnotationsToHtml(html, blockAnnotations)
})

const kindLabel = computed(() => {
  if (props.item.kind === 'inserted') return '自定义插入'
  if (props.item.userBlock?.kind === 'fork') return '已改写'
  if (props.item.hashChanged) return '官方已更新'
  return ''
})

function emitEdit() {
  emit('request-edit', props.item)
}

function emitInsert() {
  emit('request-insert', props.item)
}

function emitHide() {
  emit('request-hide', props.item)
}

function emitRestoreHidden() {
  emit('request-restore-hidden', props.item)
}

function emitRestoreOfficial() {
  emit('request-restore-official', props.item)
}

function emitTrash() {
  emit('request-trash', props.item)
}

function handleSave(markdown) {
  emit('save', { item: props.item, markdown })
}

function handleCancel() {
  emit('cancel-edit', props.item)
}

const containerRef = ref(null)

function handlePointerUp() {
  if (props.isEditing) return
  const selection = window.getSelection?.()
  if (!selection || selection.isCollapsed) return
  const anchorNode = selection.anchorNode
  if (!containerRef.value || !containerRef.value.contains(anchorNode)) return
  const text = selection.toString().trim()
  if (!text) return
  const rect = selection.getRangeAt(0).getBoundingClientRect()
  emit('request-highlight', {
    blockId: props.item.blockId,
    quote: text,
    rect: {
      top: rect.top,
      left: rect.left,
      right: rect.right,
      bottom: rect.bottom,
      width: rect.width,
      height: rect.height
    }
  })
}
</script>

<template>
  <section
    v-if="item.kind === 'hidden-placeholder'"
    class="guide-block is-hidden-placeholder"
    :data-block-id="item.blockId"
  >
    <div class="hidden-placeholder-copy">
      <span class="hidden-pill">已隐藏</span>
      <span>该官方块已在个人视图中被隐藏。</span>
    </div>
    <div class="block-actions">
      <button type="button" class="action-btn" @click="emitRestoreHidden">恢复显示</button>
    </div>
  </section>

  <article
    v-else
    ref="containerRef"
    class="guide-block"
    :class="{
      'is-fork': isForkOrInsert,
      'is-inserted': item.kind === 'inserted',
      'is-editing': isEditing,
      'is-hash-changed': item.hashChanged,
      'is-preamble': item.official?.isPreamble
    }"
    :data-block-id="item.blockId"
    @pointerup="handlePointerUp"
  >
    <div v-if="kindLabel" class="block-flag">{{ kindLabel }}</div>

    <GuideBlockEditor
      v-if="isEditing"
      :model-value="item.displayMarkdown || ''"
      @save="handleSave"
      @cancel="handleCancel"
    />

    <div
      v-else
      class="block-content markdown-content prose prose-slate max-w-none"
      v-html="displayHtml"
    ></div>

    <div v-if="canEdit && !isEditing" class="block-toolbar" aria-label="块级操作">
      <button type="button" class="action-btn" @click="emitEdit">编辑</button>
      <button type="button" class="action-btn" @click="emitInsert">插入下方</button>
      <button
        v-if="item.kind === 'official'"
        type="button"
        class="action-btn"
        @click="emitHide"
      >
        隐藏
      </button>
      <button
        v-if="isForkOrInsert"
        type="button"
        class="action-btn is-danger"
        @click="emitTrash"
      >
        移入回收站
      </button>
      <button
        v-if="item.userBlock?.kind === 'fork'"
        type="button"
        class="action-btn"
        @click="emitRestoreOfficial"
      >
        恢复官方版
      </button>
    </div>
  </article>
</template>

<style scoped>
.guide-block {
  position: relative;
  padding: 1.1rem 1.25rem 1.2rem;
  border-radius: 18px;
  background: transparent;
  transition: background 0.15s ease, box-shadow 0.15s ease;
}

.guide-block:hover .block-toolbar {
  opacity: 1;
  transform: translateY(0);
  pointer-events: auto;
}

.guide-block.is-fork,
.guide-block.is-inserted {
  background: rgba(241, 245, 249, 0.55);
  border-left: 3px solid rgba(37, 99, 235, 0.6);
}

.guide-block.is-inserted {
  border-left-color: rgba(217, 119, 6, 0.7);
}

.guide-block.is-hash-changed {
  border-right: 3px solid rgba(220, 38, 38, 0.6);
}

.guide-block.is-editing {
  background: rgba(248, 250, 252, 0.92);
  box-shadow: 0 0 0 1px rgba(37, 99, 235, 0.15);
}

.guide-block.is-hidden-placeholder {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.7rem 1rem;
  background: rgba(226, 232, 240, 0.55);
  border-radius: 12px;
  color: #475569;
  font-size: 0.88rem;
}

.hidden-placeholder-copy {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

.hidden-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.18rem 0.55rem;
  border-radius: 999px;
  background: #cbd5e1;
  color: #0f172a;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.05em;
}

.guide-block.is-preamble .block-toolbar {
  display: none;
}

.block-flag {
  display: inline-flex;
  align-items: center;
  margin-bottom: 0.35rem;
  padding: 0.12rem 0.55rem;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.14);
  color: #1d4ed8;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.05em;
}

.guide-block.is-inserted .block-flag {
  background: rgba(217, 119, 6, 0.16);
  color: #b45309;
}

.guide-block.is-hash-changed .block-flag {
  background: rgba(220, 38, 38, 0.16);
  color: #b91c1c;
}

.block-content :deep(h2) {
  margin: 0 0 0.9rem;
  color: #0f172a;
  font-size: 1.42rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.4;
}

.block-content :deep(h3) {
  margin: 1.25rem 0 0.6rem;
  color: #0f172a;
  font-size: 1.08rem;
  font-weight: 700;
}

.block-content :deep(p) {
  margin: 0 0 0.85rem;
  color: var(--learn-text-body);
  font-size: 1.02rem;
  line-height: 1.95;
}

.block-content :deep(ul),
.block-content :deep(ol) {
  margin: 0.5rem 0 0.9rem;
  padding-left: 1.3rem;
}

.block-content :deep(li) {
  color: var(--learn-text-body);
  font-size: 0.98rem;
  line-height: 1.9;
}

.block-content :deep(pre) {
  margin: 0.85rem 0 1rem;
  padding: 0.95rem 1.1rem;
  border-radius: 16px;
  background: #0f172a;
  color: #e2e8f0;
  overflow-x: auto;
}

.block-content :deep(.note-annotation) {
  padding: 0 0.15rem;
  border-radius: 4px;
  cursor: help;
}

.block-toolbar {
  position: absolute;
  top: 0.5rem;
  right: 0.75rem;
  display: inline-flex;
  gap: 0.35rem;
  padding: 0.25rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 8px 20px -12px rgba(15, 23, 42, 0.35);
  backdrop-filter: blur(4px);
  opacity: 0;
  transform: translateY(-4px);
  transition: opacity 0.15s ease, transform 0.15s ease;
  pointer-events: none;
}

.action-btn {
  display: inline-flex;
  align-items: center;
  border: 0;
  padding: 0.32rem 0.68rem;
  border-radius: 999px;
  background: transparent;
  color: #0f172a;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.action-btn:hover {
  background: rgba(37, 99, 235, 0.12);
  color: #1d4ed8;
}

.action-btn.is-danger {
  color: #b91c1c;
}

.action-btn.is-danger:hover {
  background: rgba(220, 38, 38, 0.12);
  color: #991b1b;
}

@media (max-width: 640px) {
  .block-toolbar {
    position: static;
    opacity: 1;
    pointer-events: auto;
    transform: none;
    margin-top: 0.5rem;
    box-shadow: none;
    background: rgba(241, 245, 249, 0.75);
  }
}
</style>
