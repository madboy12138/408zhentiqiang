<script setup>
import { computed, defineAsyncComponent, ref, toRef } from 'vue'
import { useUserNote } from '../../composables/notes/useUserNote'

const VditorNoteEditor = defineAsyncComponent(() => import('./VditorNoteEditor.vue'))

const props = defineProps({
  examCode: {
    type: String,
    required: true
  },
  pointId: {
    type: String,
    default: ''
  },
  pointTitle: {
    type: String,
    default: ''
  }
})

const examCodeRef = toRef(props, 'examCode')
const pointIdRef = toRef(props, 'pointId')

const {
  content,
  lastSavedAt,
  loadState,
  loadError,
  saveState,
  saveError,
  hasPointContext,
  setContent,
  flush,
  retry
} = useUserNote({ examCode: examCodeRef, pointId: pointIdRef })

const editorRef = ref(null)

const saveChipLabel = computed(() => {
  if (loadState.value === 'loading') return '载入中…'
  if (loadState.value === 'error') return '载入失败 · 点击重试'
  if (saveState.value === 'saving') return '保存中…'
  if (saveState.value === 'error') return saveError.value ? '保存失败 · 点击重试' : '保存失败'
  if (saveState.value === 'saved' && lastSavedAt.value) {
    return `已保存 · ${formatTime(lastSavedAt.value)}`
  }
  if (lastSavedAt.value) return `已保存 · ${formatTime(lastSavedAt.value)}`
  return '尚未保存'
})

const saveChipTone = computed(() => {
  if (loadState.value === 'error' || saveState.value === 'error') return 'danger'
  if (saveState.value === 'saving' || loadState.value === 'loading') return 'working'
  if (saveState.value === 'saved' || lastSavedAt.value) return 'ok'
  return 'muted'
})

const placeholder = computed(() => {
  if (!hasPointContext.value) return ''
  return '在这里记录你对该知识点的理解、错题分析或追加的推导过程。支持标题、列表、表格、代码块、公式与图片。'
})

function formatTime(ms) {
  if (!ms) return ''
  try {
    const date = new Date(Number(ms))
    const h = String(date.getHours()).padStart(2, '0')
    const m = String(date.getMinutes()).padStart(2, '0')
    return `${h}:${m}`
  } catch {
    return ''
  }
}

function handleEditorUpdate(next) {
  setContent(next)
}

function handleRetryChip() {
  retry().catch(() => {})
}

function handleManualSave() {
  flush().catch(() => {})
}

async function appendPlainSnippet(snippet) {
  if (!hasPointContext.value) return
  editorRef.value?.insertSnippet?.(snippet)
}

function focusEditor() {
  editorRef.value?.focus?.()
}

defineExpose({
  appendPlainSnippet,
  focusEditor
})
</script>

<template>
  <section class="notes-panel learn-glass-card">
    <header class="notes-header">
      <div class="notes-title">
        <span class="notes-eyebrow learn-eyebrow">我的笔记</span>
        <h3>{{ pointTitle || (hasPointContext ? pointId : '请选择一个知识点') }}</h3>
        <p v-if="hasPointContext">像使用笔记软件一样排版，支持图片、表格、代码块与公式；解析区划词可一键加入。</p>
        <p v-else>左侧选中一个考点后，这里就会自动加载你在该考点的笔记。</p>
      </div>

      <div class="notes-actions" v-if="hasPointContext">
        <button
          type="button"
          class="notes-chip"
          :class="`is-${saveChipTone}`"
          @click="saveChipTone === 'danger' ? handleRetryChip() : handleManualSave()"
          :title="saveError || loadError || ''"
        >
          {{ saveChipLabel }}
        </button>
      </div>
    </header>

    <div class="notes-divider" aria-hidden="true"></div>

    <section v-if="!hasPointContext" class="notes-empty">
      <span class="notes-empty-badge">等待知识点</span>
      <p>还没选中知识点。请先在左侧的知识点树里点一个节点。</p>
    </section>

    <section v-else-if="loadState === 'loading'" class="notes-empty">
      <span class="notes-empty-badge">加载中</span>
      <p>正在拉取你在该知识点的笔记…</p>
    </section>

    <section v-else-if="loadState === 'error'" class="notes-empty">
      <span class="notes-empty-badge">加载失败</span>
      <p>{{ loadError || '加载失败，请稍后重试。' }}</p>
      <button type="button" class="learn-btn learn-btn-subtle" @click="retry">重试</button>
    </section>

    <section v-else class="notes-editor">
      <VditorNoteEditor
        ref="editorRef"
        :content="content"
        :placeholder="placeholder"
        @update:content="handleEditorUpdate"
      />
    </section>
  </section>
</template>

<style scoped>
.notes-panel {
  display: grid;
  gap: 0;
  width: 100%;
  max-width: 64rem;
  margin-inline: auto;
  padding: 0;
  overflow: hidden;
}

.notes-header {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 1rem 1.4rem;
  align-items: start;
  padding: 1.15rem 1.25rem 1rem;
}

.notes-divider {
  height: 1px;
  background: var(--learn-line-muted);
  margin: 0 1.25rem;
}

.notes-title {
  display: grid;
  gap: 0.34rem;
  min-width: 0;
}

.notes-title h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 1.2rem;
  letter-spacing: -0.02em;
}

.notes-title p {
  margin: 0;
  color: var(--learn-text-body);
  font-size: 0.9rem;
  line-height: 1.72;
}

.notes-actions {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.notes-chip {
  border: 0;
  cursor: pointer;
  border-radius: 999px;
  padding: 0.32rem 0.7rem;
  font-size: 0.78rem;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.notes-chip.is-ok {
  background: rgba(5, 150, 105, 0.12);
  color: #047857;
}

.notes-chip.is-working {
  background: rgba(37, 99, 235, 0.12);
  color: var(--learn-primary-strong, #1d4ed8);
}

.notes-chip.is-danger {
  background: rgba(220, 38, 38, 0.12);
  color: #b91c1c;
}

.notes-chip.is-muted {
  background: var(--learn-line-faint, #f1f5f9);
  color: var(--learn-text-body, #475569);
}

.notes-empty {
  display: grid;
  gap: 0.5rem;
  padding: 1.4rem 1.5rem 1.6rem;
  justify-items: start;
}

.notes-empty-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.64rem;
  background: var(--learn-line-faint, #f1f5f9);
  color: var(--learn-text-body, #334155);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.notes-editor {
  padding: 0.6rem 0.75rem 0.85rem;
  min-height: 28rem;
  display: flex;
  position: relative;
  overflow: visible;
  isolation: isolate;
}

.notes-editor :deep(.vditor) {
  flex: 1;
  position: relative;
  border-radius: var(--learn-radius-md, 16px);
  border: 1px solid var(--learn-line-muted, rgba(226, 232, 240, 0.9));
  min-height: 26rem;
  overflow: visible;
  background: var(--learn-panel-bg-white, #ffffff);
}

.notes-editor :deep(.vditor-toolbar) {
  position: sticky;
  top: 0;
  z-index: 4;
}

.notes-editor :deep(.vditor-toolbar__item) {
  z-index: 5;
}

.notes-editor :deep(.vditor-toolbar__item .vditor-tooltipped::before),
.notes-editor :deep(.vditor-toolbar__item .vditor-tooltipped::after),
.notes-editor :deep(.vditor-panel) {
  z-index: 6;
}

@media (max-width: 820px) {
  .notes-header {
    grid-template-columns: 1fr;
  }

  .notes-actions {
    justify-content: flex-start;
  }

  .notes-editor {
    min-height: 22rem;
  }
}
</style>
