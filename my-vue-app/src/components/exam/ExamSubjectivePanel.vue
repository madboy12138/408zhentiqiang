<script setup>
defineProps({
  question: {
    type: Object,
    required: true
  },
  answer: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['update-subjective-answer'])
</script>

<template>
  <section class="exam-subjective-panel">
    <textarea
      class="exam-subjective-input"
      :value="answer.subjectiveAnswer"
      maxlength="5000"
      placeholder="按正式考试的节奏写下推导过程和关键结论。"
      @input="emit('update-subjective-answer', question.questionUid, $event.target.value)"
    ></textarea>
  </section>
</template>

<style scoped>
.exam-subjective-panel {
  display: block;
}

.exam-subjective-input {
  width: 100%;
  min-height: 280px;
  resize: vertical;
  border-radius: 22px;
  border: 1px solid rgba(203, 213, 225, 0.95);
  background: #ffffff;
  padding: 1rem 1.05rem;
  color: #334155;
  font-size: 0.92rem;
  line-height: 1.9;
}

.exam-subjective-input:focus {
  outline: 2px solid rgba(96, 165, 250, 0.28);
  border-color: #60a5fa;
}
</style>
