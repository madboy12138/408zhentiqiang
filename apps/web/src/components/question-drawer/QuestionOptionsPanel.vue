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
  border: 1px solid rgba(255, 255, 255, 0.78);
  border-radius: 18px;
  padding: 0.72rem 0.76rem;
  background: var(--learn-panel-bg-solid);
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: var(--learn-panel-shadow-soft);
}

.option-btn:hover {
  background: #f1f5f9;
  transform: translateY(-1px);
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.05);
}

.option-btn:disabled {
  cursor: not-allowed;
}

.option-key {
  width: 1.7rem;
  height: 1.7rem;
  flex-shrink: 0;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--learn-text-body);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.78rem;
  font-weight: 700;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08), inset 0 0 0 1px rgba(226, 232, 240, 0.55);
}

.option-text {
  display: grid;
  gap: 0.3rem;
  font-size: 0.88rem;
  color: var(--learn-text-body);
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
  border-color: rgba(191, 219, 254, 0.92);
  background:
    radial-gradient(circle at top left, rgba(219, 234, 254, 0.8), transparent 38%),
    linear-gradient(180deg, rgba(239, 246, 255, 0.96) 0%, rgba(244, 247, 255, 0.96) 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.82),
    0 14px 26px rgba(37, 99, 235, 0.12);
}

.option-btn.is-active .option-key {
  background: #2563eb;
  color: #fff;
  box-shadow: none;
}

.option-btn.is-correct {
  border-color: rgba(134, 239, 172, 0.88);
  background: linear-gradient(180deg, rgba(240, 253, 244, 0.98) 0%, rgba(220, 252, 231, 0.92) 100%);
  box-shadow: 0 14px 24px rgba(34, 197, 94, 0.08);
}

.option-btn.is-correct .option-key {
  background: #22c55e;
  color: #fff;
  box-shadow: none;
}

.option-btn.is-wrong-selected {
  border-color: rgba(252, 165, 165, 0.88);
  background: linear-gradient(180deg, rgba(254, 242, 242, 0.98) 0%, rgba(255, 241, 242, 0.92) 100%);
  box-shadow: 0 14px 24px rgba(239, 68, 68, 0.08);
}

.option-btn.is-wrong-selected .option-key {
  background: #ef4444;
  color: #fff;
  box-shadow: none;
}

.option-btn.is-muted {
  background: #f8fafc;
}

.option-btn.is-muted .option-key {
  background: #ffffff;
  color: #6b7280;
}

.option-btn.is-muted .option-text {
  color: var(--learn-text-muted);
}

.option-btn.is-locked {
  box-shadow: none;
}

@media (max-width: 640px) {
  .option-text :deep(img) {
    max-width: min(100%, 200px);
    max-height: 150px;
  }
}
</style>
