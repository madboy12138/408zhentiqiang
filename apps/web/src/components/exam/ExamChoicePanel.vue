<script setup>
defineProps({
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

const emit = defineEmits(['select-option'])
</script>

<template>
  <section class="options-grid">
    <button
      v-for="option in question.options"
      :key="option.key"
      type="button"
      class="option-item"
      :class="{ active: answer.selectedOption === option.key }"
      @click="emit('select-option', question.questionUid, option.key)"
    >
      <span class="option-key">{{ option.key }}</span>
      <span class="option-text markdown-content" v-html="renderMarkdown(option.text)"></span>
    </button>
  </section>
</template>

<style scoped>
.options-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 24px;
}

.option-item {
  width: 100%;
  border: 1px solid #eaecef;
  border-radius: 8px;
  background: #ffffff;
  min-height: 48px;
  padding: 8px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  text-align: left;
  cursor: pointer;
  transition: all 0.2s ease;
}

.option-item:hover {
  border-color: #4f80ff;
  background-color: #f5f8ff;
  color: #4f80ff;
}

.option-item.active {
  border-color: #4f80ff;
  background-color: #f5f8ff;
  color: #4f80ff;
}

.option-key {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #f2f4f7;
  color: #475467;
  display: inline-grid;
  place-items: center;
  font-size: 0.78rem;
  font-weight: 800;
  flex-shrink: 0;
  transition: inherit;
}

.option-item:hover .option-key,
.option-item.active .option-key {
  background: #4f80ff;
  color: #ffffff;
}

.option-text {
  min-width: 0;
  color: inherit;
  font-size: 15px;
  line-height: 1.8;
}

.option-text :deep(p) {
  margin: 0;
}
</style>
