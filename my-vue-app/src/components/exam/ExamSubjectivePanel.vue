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
    <div v-if="question.subQuestions?.length" class="exam-sub-question-list">
      <article v-for="item in question.subQuestions" :key="item.id" class="exam-sub-question">
        <h4>小问 {{ item.id }}</h4>
        <p>{{ item.stem }}</p>
      </article>
    </div>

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
  display: grid;
  gap: 0.8rem;
}

.exam-sub-question-list {
  display: grid;
  gap: 0.55rem;
}

.exam-sub-question {
  border-radius: 18px;
  border: 1px solid rgba(219, 227, 238, 0.9);
  background: #ffffff;
  padding: 0.82rem 0.9rem;
}

.exam-sub-question h4 {
  margin: 0;
  color: #0f172a;
  font-size: 0.88rem;
}

.exam-sub-question p {
  margin: 0.42rem 0 0;
  color: #475569;
  line-height: 1.7;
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
