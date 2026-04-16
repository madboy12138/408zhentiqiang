<script setup>
import { computed } from 'vue'
import FormulaMathField from '../formula/FormulaMathField.vue'

const props = defineProps({
  isLoggedIn: {
    type: Boolean,
    default: false
  },
  draftText: {
    type: String,
    default: ''
  },
  draftHint: {
    type: String,
    default: ''
  },
  characterCount: {
    type: Number,
    default: 0
  },
  submissionSummary: {
    type: String,
    default: ''
  },
  canResubmit: {
    type: Boolean,
    default: false
  },
  submitDisabled: {
    type: Boolean,
    default: true
  },
  hasLatestAnswer: {
    type: Boolean,
    default: false
  },
  latestAnswer: {
    type: String,
    default: ''
  },
  renderMarkdown: {
    type: Function,
    required: true
  }
})

const emit = defineEmits(['update-draft', 'submit'])

function normalizeToken(value) {
  return String(value || '').trim()
}

function unwrapFormula(value) {
  let text = normalizeToken(value)
  let changed = true
  while (changed && text) {
    changed = false
    if ((text.startsWith('$$') && text.endsWith('$$')) || (text.startsWith('\\[') && text.endsWith('\\]'))) {
      text = text.slice(2, -2).trim()
      changed = true
      continue
    }
    if ((text.startsWith('$') && text.endsWith('$')) || (text.startsWith('\\(') && text.endsWith('\\)'))) {
      text = text.startsWith('$') ? text.slice(1, -1).trim() : text.slice(2, -2).trim()
      changed = true
    }
  }
  return text
}

function wrapFormulaMarkdown(value) {
  const text = unwrapFormula(value)
  return text ? `$$${text}$$` : ''
}

const previewMarkdown = computed(() => wrapFormulaMarkdown(props.draftText))
const latestPreviewMarkdown = computed(() => wrapFormulaMarkdown(props.latestAnswer))
const formulaValue = computed({
  get: () => props.draftText,
  set: (value) => emit('update-draft', String(value || ''))
})
</script>

<template>
  <div class="blank-panel">
    <section class="blank-workspace learn-glass-card">
      <div class="blank-head">
        <div>
          <span class="blank-label">我的答案</span>
          <p class="blank-helper">{{ draftHint }}</p>
        </div>
        <span class="blank-count">{{ characterCount }} 字符</span>
      </div>

      <FormulaMathField
        v-model="formulaValue"
        :disabled="!isLoggedIn"
        placeholder="请输入公式答案"
        aria-label="填空题公式输入框"
      />

      <div class="blank-preview-card">
        <strong>实时预览</strong>
        <div v-if="previewMarkdown" class="markdown-content" v-html="renderMarkdown(previewMarkdown)"></div>
        <p v-else class="blank-empty">输入后显示公式预览。</p>
      </div>

      <div class="blank-actions">
        <span class="blank-status">{{ submissionSummary }}</span>
        <button
          v-if="canResubmit"
          type="button"
          class="secondary learn-btn learn-btn-secondary"
          :disabled="submitDisabled"
          @click="emit('submit')"
        >
          再次提交答案
        </button>
      </div>
    </section>

    <section v-if="hasLatestAnswer" class="blank-latest-card learn-glass-card">
      <div class="blank-latest-head">
        <div>
          <h3>最近一次提交</h3>
          <p>{{ submissionSummary }}</p>
        </div>
      </div>
      <div class="markdown-content" v-html="renderMarkdown(latestPreviewMarkdown)"></div>
    </section>
  </div>
</template>

<style scoped>
.blank-panel {
  display: grid;
  gap: 0.75rem;
}

.blank-workspace,
.blank-latest-card {
  display: grid;
  gap: 0.75rem;
  padding: 0.9rem;
}

.blank-head,
.blank-actions,
.blank-latest-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.blank-label {
  display: block;
  margin-bottom: 0.5rem;
  font-size: 0.88rem;
  color: var(--learn-text-body);
  font-weight: 800;
}

.blank-helper,
.blank-status,
.blank-latest-head p,
.blank-empty {
  margin: 0.2rem 0 0;
  color: var(--learn-text-muted);
  font-size: 0.82rem;
  line-height: 1.6;
}

.blank-count {
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.74);
  border-radius: 999px;
  background: var(--learn-primary-soft);
  color: var(--learn-primary-strong);
  padding: 0.28rem 0.62rem;
  font-size: 0.78rem;
  font-weight: 800;
}

.blank-preview-card {
  display: grid;
  gap: 0.5rem;
  border: 1px solid rgba(226, 232, 240, 0.82);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.92);
  padding: 0.75rem 0.8rem;
}

.blank-preview-card strong,
.blank-latest-head h3 {
  margin: 0;
  color: var(--learn-text-strong);
  font-size: 0.92rem;
}

.blank-actions {
  align-items: center;
}

.markdown-content :deep(p) {
  margin: 0;
}

@media (max-width: 640px) {
  .blank-head,
  .blank-actions,
  .blank-latest-head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
