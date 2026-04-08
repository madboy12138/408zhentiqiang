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
  <section class="exam-option-grid">
    <button
      v-for="option in question.options"
      :key="option.key"
      type="button"
      class="exam-option-btn"
      :class="{ active: answer.selectedOption === option.key }"
      @click="emit('select-option', question.questionUid, option.key)"
    >
      <span class="option-key">{{ option.key }}</span>
      <span class="option-text markdown-content" v-html="renderMarkdown(option.text)"></span>
    </button>
  </section>
</template>

<style scoped>
.exam-option-grid {
  display: grid;
  gap: 0.68rem;
}

.exam-option-btn {
  width: 100%;
  border: 1px solid rgba(219, 227, 238, 0.92);
  border-radius: 18px;
  background: #ffffff;
  padding: 0.82rem 0.9rem;
  display: flex;
  align-items: flex-start;
  gap: 0.7rem;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.18s ease;
}

.exam-option-btn:hover {
  border-color: rgba(96, 165, 250, 0.42);
  box-shadow: 0 16px 30px rgba(37, 99, 235, 0.08);
  transform: translateY(-1px);
}

.exam-option-btn.active {
  border-color: #2563eb;
  background: #eff6ff;
  box-shadow: 0 18px 32px rgba(37, 99, 235, 0.12);
}

.option-key {
  width: 2rem;
  height: 2rem;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  display: inline-grid;
  place-items: center;
  font-size: 0.8rem;
  font-weight: 800;
  flex-shrink: 0;
}

.exam-option-btn.active .option-key {
  background: #2563eb;
  color: #ffffff;
}

.option-text {
  display: flex;
  align-items: center;
  min-width: 0;
  min-height: 2rem;
  color: #334155;
  font-size: 0.92rem;
  line-height: 1.75;
}

.option-text :deep(p) {
  margin: 0;
}
</style>
