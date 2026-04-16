<script setup>
import { computed } from 'vue'
import FormulaMathField from '../formula/FormulaMathField.vue'

const props = defineProps({
  question: {
    type: Object,
    required: true
  },
  answer: {
    type: Object,
    required: true
  },
  renderMarkdown: {
    type: Function,
    required: true
  }
})

const emit = defineEmits(['update-subjective-answer'])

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

const formulaPreview = computed(() => {
  const text = unwrapFormula(props.answer?.subjectiveAnswer)
  return text ? `$$${text}$$` : ''
})

const formulaValue = computed({
  get: () => String(props.answer?.subjectiveAnswer || ''),
  set: (value) => emit('update-subjective-answer', props.question.questionUid, String(value || ''))
})
</script>

<template>
  <section class="exam-blank-panel">
    <div class="blank-panel-head">
      <div>
        <span class="blank-step-chip">作答方式</span>
        <h3 class="blank-title">填空题作答</h3>
      </div>
      <p class="blank-tip">交卷后立即判分。</p>
    </div>

    <FormulaMathField
      v-model="formulaValue"
      placeholder="请输入公式答案"
      aria-label="模考填空题公式输入框"
    />

    <div class="blank-preview-box">
      <strong>实时预览</strong>
      <div v-if="formulaPreview" class="markdown-content" v-html="renderMarkdown(formulaPreview)"></div>
      <p v-else class="blank-empty">输入后显示公式预览。</p>
    </div>
  </section>
</template>

<style scoped>
.exam-blank-panel {
  display: grid;
  gap: 16px;
}

.blank-panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.blank-step-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 0 8px;
  border-radius: 4px;
  border: 1px solid #eaecef;
  background: #ffffff;
  color: #4f80ff;
  font-size: 12px;
  font-weight: 800;
}

.blank-title {
  margin: 10px 0 0;
  color: #1f2937;
  font-size: 16px;
  font-weight: 800;
}

.blank-tip,
.blank-empty {
  margin: 0;
  color: #667085;
  font-size: 14px;
  line-height: 1.7;
}

.blank-preview-box {
  display: grid;
  gap: 0.6rem;
  padding: 0.9rem;
  border: 1px solid #eaecef;
  border-radius: 8px;
  background: #fafafa;
}

.blank-preview-box strong {
  color: #1f2937;
  font-size: 14px;
}

.markdown-content :deep(p) {
  margin: 0;
}

@media (max-width: 640px) {
  .blank-panel-head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
