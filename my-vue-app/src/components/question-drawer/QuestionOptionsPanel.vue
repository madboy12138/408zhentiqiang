<script setup>
/**
 * QuestionOptionsPanel
 * 抽屉选择题选项区，负责选项渲染、状态高亮与提交后锁定。
 */
const props = defineProps({
  options: {
    type: Array,
    default: () => []
  },
  selectedOption: {
    type: String,
    default: ''
  },
  isSubmitted: {
    type: Boolean,
    default: false
  },
  correctAnswer: {
    type: String,
    default: ''
  },
  canSelect: {
    type: Boolean,
    default: true
  },
  renderMarkdown: {
    type: Function,
    required: true
  }
})

const emit = defineEmits(['select'])

function getOptionButtonClass(optionKey) {
  if (!props.isSubmitted) {
    return {
      'is-active': props.selectedOption === optionKey,
      'is-locked': !props.canSelect
    }
  }

  const isCorrectOption = optionKey === props.correctAnswer
  const isWrongSelected = props.selectedOption === optionKey && optionKey !== props.correctAnswer

  return {
    'is-correct': isCorrectOption,
    'is-wrong-selected': isWrongSelected,
    'is-muted': !isCorrectOption && !isWrongSelected,
    'is-locked': true
  }
}

function onSelect(optionKey) {
  if (props.isSubmitted || !props.canSelect) return
  emit('select', optionKey)
}
</script>

<template>
  <div class="option-grid">
    <button
      v-for="option in options"
      :key="option.key"
      class="option-btn"
      :class="getOptionButtonClass(option.key)"
      :disabled="isSubmitted || !canSelect"
      @click="onSelect(option.key)"
    >
      <span class="option-key">{{ option.key }}</span>
      <div class="option-text markdown-content" v-html="renderMarkdown(option.text)"></div>
    </button>
  </div>
</template>

<style scoped>
.option-grid {
  display: grid;
  gap: 0.6rem;
}

.option-btn {
  width: 100%;
  display: flex;
  align-items: flex-start;
  gap: 0.55rem;
  text-align: left;
  border: 1px solid #dbe3ee;
  border-radius: 10px;
  padding: 0.6rem 0.65rem;
  background: #fff;
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, box-shadow 0.2s ease;
}

.option-btn:hover {
  border-color: #94a3b8;
  background: #f8fafc;
}

.option-btn:disabled {
  cursor: not-allowed;
}

.option-key {
  width: 1.7rem;
  height: 1.7rem;
  flex-shrink: 0;
  border-radius: 999px;
  background: #f1f5f9;
  color: #0f172a;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.78rem;
  font-weight: 700;
}

.option-text {
  display: grid;
  gap: 0.3rem;
  font-size: 0.88rem;
  color: #334155;
  flex: 1;
  min-width: 0;
}

.option-text :deep(p) {
  margin: 0;
  line-height: 1.45;
}

.option-text :deep(img) {
  display: block;
  width: auto;
  max-width: min(100%, 240px);
  max-height: 180px;
  object-fit: contain;
  margin: 0.1rem 0;
  border: 1px solid #dbe3ee;
  border-radius: 10px;
  background: #ffffff;
}

.option-text :deep(.katex-display) {
  margin: 0.2rem 0;
}

.option-btn.is-active {
  border-color: #60a5fa;
  background: #eff6ff;
  box-shadow: 0 0 0 1px rgba(59, 130, 246, 0.12);
}

.option-btn.is-active .option-key {
  background: #2563eb;
  color: #fff;
}

.option-btn.is-correct {
  border-color: #86efac;
  background: #f0fdf4;
}

.option-btn.is-correct .option-key {
  background: #22c55e;
  color: #fff;
}

.option-btn.is-wrong-selected {
  border-color: #fca5a5;
  background: #fef2f2;
}

.option-btn.is-wrong-selected .option-key {
  background: #ef4444;
  color: #fff;
}

.option-btn.is-muted {
  border-color: #e2e8f0;
  background: #f8fafc;
}

.option-btn.is-muted .option-key {
  background: #e2e8f0;
  color: #64748b;
}

.option-btn.is-muted .option-text {
  color: #64748b;
}

.option-btn.is-locked {
  border-style: dashed;
  background: #f8fafc;
}

@media (max-width: 640px) {
  .option-text :deep(img) {
    max-width: min(100%, 200px);
    max-height: 150px;
  }
}
</style>
