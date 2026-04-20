<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'

const props = defineProps({
  modelValue: {
    type: String,
    default: ''
  },
  placeholder: {
    type: String,
    default: '在此编辑本块内容（支持 Markdown、公式 $…$、$$…$$）'
  },
  autosaveInterval: {
    type: Number,
    default: 2000
  }
})

const emit = defineEmits(['update:modelValue', 'save', 'cancel'])

const draft = ref(props.modelValue)
const saveTimer = ref(null)
const savingState = ref('idle')

watch(
  () => props.modelValue,
  (value) => {
    if (value !== draft.value) {
      draft.value = value
    }
  }
)

function scheduleAutosave() {
  clearTimeout(saveTimer.value)
  savingState.value = 'pending'
  saveTimer.value = setTimeout(() => {
    savingState.value = 'saving'
    emit('save', draft.value)
    emit('update:modelValue', draft.value)
    savingState.value = 'saved'
  }, props.autosaveInterval)
}

function handleInput(event) {
  draft.value = event.target.value
  scheduleAutosave()
}

function handleBlur() {
  if (savingState.value !== 'pending') return
  clearTimeout(saveTimer.value)
  savingState.value = 'saving'
  emit('save', draft.value)
  emit('update:modelValue', draft.value)
  savingState.value = 'saved'
}

function handleCancel() {
  clearTimeout(saveTimer.value)
  emit('cancel')
}

function handleSaveNow() {
  clearTimeout(saveTimer.value)
  savingState.value = 'saving'
  emit('save', draft.value)
  emit('update:modelValue', draft.value)
  savingState.value = 'saved'
}

onBeforeUnmount(() => {
  clearTimeout(saveTimer.value)
  if (savingState.value === 'pending') {
    emit('save', draft.value)
    emit('update:modelValue', draft.value)
  }
})
</script>

<template>
  <div class="guide-block-editor">
    <textarea
      :value="draft"
      class="editor-textarea"
      rows="10"
      :placeholder="placeholder"
      spellcheck="false"
      @input="handleInput"
      @blur="handleBlur"
    ></textarea>
    <footer class="editor-toolbar">
      <span class="editor-status" :data-state="savingState">
        <template v-if="savingState === 'pending'">编辑中，2 秒后自动保存…</template>
        <template v-else-if="savingState === 'saving'">保存中…</template>
        <template v-else-if="savingState === 'saved'">已保存</template>
        <template v-else>已进入编辑态 · 支持 Markdown 语法</template>
      </span>
      <div class="editor-actions">
        <button type="button" class="editor-btn is-ghost" @click="handleCancel">退出编辑</button>
        <button type="button" class="editor-btn is-primary" @click="handleSaveNow">立即保存</button>
      </div>
    </footer>
    <p class="editor-hint">
      P0 先提供纯文本编辑，后续将切换为 tiptap 富文本编辑器（图片粘贴、公式可视化、链接卡片）。
    </p>
  </div>
</template>

<style scoped>
.guide-block-editor {
  display: grid;
  gap: 0.6rem;
  padding: 0.85rem;
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.92);
  border: 1px solid rgba(148, 163, 184, 0.32);
}

.editor-textarea {
  width: 100%;
  min-height: 12rem;
  padding: 0.85rem 1rem;
  border: 1px solid rgba(148, 163, 184, 0.35);
  border-radius: 12px;
  background: #ffffff;
  font-family: 'SF Mono', 'JetBrains Mono', Menlo, Consolas, monospace;
  font-size: 0.92rem;
  line-height: 1.7;
  color: #0f172a;
  resize: vertical;
}

.editor-textarea:focus {
  outline: none;
  border-color: rgba(37, 99, 235, 0.6);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.18);
}

.editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.8rem;
  flex-wrap: wrap;
}

.editor-status {
  font-size: 0.78rem;
  color: var(--learn-text-muted, #64748b);
  letter-spacing: 0.02em;
}

.editor-status[data-state='pending'] {
  color: #b45309;
}

.editor-status[data-state='saved'] {
  color: #059669;
}

.editor-actions {
  display: inline-flex;
  gap: 0.5rem;
}

.editor-btn {
  padding: 0.4rem 0.85rem;
  border-radius: 999px;
  border: 1px solid transparent;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.editor-btn.is-ghost {
  background: transparent;
  border-color: rgba(148, 163, 184, 0.5);
  color: #475569;
}

.editor-btn.is-ghost:hover {
  background: rgba(226, 232, 240, 0.6);
}

.editor-btn.is-primary {
  background: #2563eb;
  color: #ffffff;
}

.editor-btn.is-primary:hover {
  background: #1d4ed8;
}

.editor-hint {
  margin: 0;
  color: var(--learn-text-muted, #94a3b8);
  font-size: 0.74rem;
  line-height: 1.5;
}
</style>
