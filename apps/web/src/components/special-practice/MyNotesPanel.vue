<script setup>
import { computed, ref, toRef, watch } from 'vue'
import { useUserNote } from '../../composables/notes/useUserNote'
import { useMarkdownRuntime } from '../../composables/useMarkdownRuntime'
import MyNotesErrorsImporter from './MyNotesErrorsImporter.vue'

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

const { renderMarkdown, ensureMarkdownRuntime } = useMarkdownRuntime()

watch(
  () => props.pointId,
  () => {
    ensureMarkdownRuntime()
  },
  { immediate: true }
)

const {
  content,
  lastSavedAt,
  loadState,
  loadError,
  saveState,
  saveError,
  hasPointContext,
  setContent,
  appendSnippet,
  replaceRange,
  flush,
  retry,
  polish
} = useUserNote({ examCode: examCodeRef, pointId: pointIdRef })

const viewMode = ref('edit')
const importerOpen = ref(false)

const textareaRef = ref(null)

const renderedHtml = computed(() => renderMarkdown(content.value || ''))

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
  return '在这里记录你对该知识点的理解、错题分析或追加的推导过程。\n\n支持 Markdown 与 $\\LaTeX$ 数学公式。'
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

function handleInput(event) {
  setContent(event.target.value)
}

function handleRetryChip() {
  retry().catch(() => {})
}

function handleManualSave() {
  flush().catch(() => {})
}

function handleOpenImporter() {
  if (!hasPointContext.value) return
  importerOpen.value = true
}

function handleImporterClose() {
  importerOpen.value = false
}

function handleImporterInsert(snippets) {
  importerOpen.value = false
  if (!Array.isArray(snippets) || !snippets.length) return
  snippets.forEach((snippet) => appendSnippet(snippet))
  if (viewMode.value !== 'edit') {
    viewMode.value = 'edit'
  }
}

async function appendPlainSnippet(snippet) {
  if (!hasPointContext.value) return
  viewMode.value = 'edit'
  appendSnippet(snippet)
}

async function appendPolishedSnippet({ rawText, pointTitle, footer }) {
  if (!hasPointContext.value) return
  viewMode.value = 'edit'
  const placeholderSnippet = `> _润色中…_`
  appendSnippet(placeholderSnippet)
  try {
    const result = await polish({ rawText, pointTitle: pointTitle || props.pointTitle })
    const text = String(result?.polishedText || rawText).trim()
    const fallback = Boolean(result?.fallback)
    const lines = text
      .split(/\r?\n/)
      .map((line) => `> ${line}`)
      .join('\n')
    const footerLine = fallback
      ? `> —— ${footer || '来源'} · AI 润色失败，已插入原文`
      : `> —— ${footer || '来源'} · AI 润色`
    const replacement = `${lines}\n>\n${footerLine}`
    replaceRange({ marker: placeholderSnippet, replacement })
  } catch (error) {
    const fallbackLines = rawText
      .split(/\r?\n/)
      .map((line) => `> ${line}`)
      .join('\n')
    const replacement = `${fallbackLines}\n>\n> —— ${footer || '来源'} · AI 润色失败，已插入原文`
    replaceRange({ marker: placeholderSnippet, replacement })
  }
}

function focusEditor() {
  if (viewMode.value !== 'edit') viewMode.value = 'edit'
  requestAnimationFrame(() => {
    textareaRef.value?.focus()
  })
}

defineExpose({
  appendPlainSnippet,
  appendPolishedSnippet,
  focusEditor
})
</script>

<template>
  <section class="notes-panel">
    <header class="notes-header learn-glass-card">
      <div class="notes-title">
        <span class="notes-eyebrow learn-eyebrow">我的笔记</span>
        <h3>{{ pointTitle || (hasPointContext ? pointId : '请选择一个知识点') }}</h3>
        <p v-if="hasPointContext">按知识点维护一份属于你自己的笔记，可从练题解析中一键摘录，也可交给 AI 润色。</p>
        <p v-else>左侧选中一个考点后，这里就会自动加载你在该考点的笔记。</p>
      </div>

      <div class="notes-actions" v-if="hasPointContext">
        <div class="notes-mode-switch" role="tablist">
          <button
            type="button"
            role="tab"
            :aria-selected="viewMode === 'edit'"
            :class="['notes-mode-btn', { 'is-active': viewMode === 'edit' }]"
            @click="viewMode = 'edit'"
          >
            写作
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="viewMode === 'preview'"
            :class="['notes-mode-btn', { 'is-active': viewMode === 'preview' }]"
            @click="viewMode = 'preview'"
          >
            预览
          </button>
        </div>

        <button
          type="button"
          class="notes-chip"
          :class="`is-${saveChipTone}`"
          @click="saveChipTone === 'danger' ? handleRetryChip() : handleManualSave()"
          :title="saveError || loadError || ''"
        >
          {{ saveChipLabel }}
        </button>

        <button
          type="button"
          class="notes-import-btn learn-btn learn-btn-subtle"
          @click="handleOpenImporter"
        >
          从错题导入
        </button>
      </div>
    </header>

    <section v-if="!hasPointContext" class="notes-empty learn-inline-state">
      <span class="notes-empty-badge">等待知识点</span>
      <p>还没选中知识点。请先在左侧的知识点树里点一个节点。</p>
    </section>

    <section v-else-if="loadState === 'loading'" class="notes-empty learn-inline-state">
      <span class="notes-empty-badge">加载中</span>
      <p>正在拉取你在该知识点的笔记…</p>
    </section>

    <section v-else-if="loadState === 'error'" class="notes-empty learn-inline-state">
      <span class="notes-empty-badge">加载失败</span>
      <p>{{ loadError || '加载失败，请稍后重试。' }}</p>
      <button type="button" class="learn-btn learn-btn-subtle" @click="retry">重试</button>
    </section>

    <section v-else-if="viewMode === 'edit'" class="notes-editor">
      <textarea
        ref="textareaRef"
        class="notes-textarea"
        :value="content"
        :placeholder="placeholder"
        spellcheck="false"
        @input="handleInput"
      ></textarea>
    </section>

    <article
      v-else
      class="notes-preview prose prose-slate max-w-none markdown-content learn-glass-panel"
      v-html="renderedHtml"
    ></article>

    <MyNotesErrorsImporter
      v-if="importerOpen"
      :exam-code="examCode"
      :point-id="pointId"
      :point-title="pointTitle"
      @close="handleImporterClose"
      @insert="handleImporterInsert"
    />
  </section>
</template>

<style scoped>
.notes-panel {
  display: grid;
  gap: 1.25rem;
  width: 100%;
  max-width: 64rem;
  margin-inline: auto;
  padding-bottom: 0.35rem;
}

.notes-header {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 1rem 1.4rem;
  align-items: start;
  padding: 1rem 1.1rem;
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

.notes-mode-switch {
  display: inline-flex;
  background: #f1f5f9;
  border-radius: 10px;
  padding: 3px;
}

.notes-mode-btn {
  border: 0;
  background: transparent;
  padding: 0.35rem 0.85rem;
  border-radius: 8px;
  font-size: 0.85rem;
  color: var(--learn-text-body);
  cursor: pointer;
}

.notes-mode-btn.is-active {
  background: #ffffff;
  color: var(--learn-text-strong);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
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
  color: #1d4ed8;
}

.notes-chip.is-danger {
  background: rgba(220, 38, 38, 0.12);
  color: #b91c1c;
}

.notes-chip.is-muted {
  background: #e2e8f0;
  color: #475569;
}

.notes-empty {
  display: grid;
  gap: 0.5rem;
  padding: 1.4rem 1.5rem;
  justify-items: start;
}

.notes-empty-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.3rem 0.64rem;
  background: #e2e8f0;
  color: #334155;
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.notes-editor {
  border-radius: 20px;
  background: #ffffff;
  border: 1px solid rgba(226, 232, 240, 0.9);
  padding: 0.75rem 0.9rem;
  min-height: 24rem;
  display: flex;
}

.notes-textarea {
  flex: 1;
  min-height: 22rem;
  width: 100%;
  border: 0;
  outline: none;
  resize: vertical;
  background: transparent;
  color: #0f172a;
  font-family: 'JetBrains Mono', 'Fira Code', Menlo, Consolas, 'Segoe UI Mono', ui-monospace, monospace;
  font-size: 0.92rem;
  line-height: 1.78;
}

.notes-preview {
  padding: 1.8rem 2rem;
  min-height: 20rem;
}

@media (max-width: 820px) {
  .notes-header {
    grid-template-columns: 1fr;
  }

  .notes-actions {
    justify-content: flex-start;
  }

  .notes-editor {
    min-height: 18rem;
  }

  .notes-preview {
    padding: 1.4rem 1.15rem;
  }
}
</style>
