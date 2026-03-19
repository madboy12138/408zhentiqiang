<script setup>
const props = defineProps({
  questions: {
    type: Array,
    required: true
  },
  currentQuestionUid: {
    type: String,
    default: ''
  },
  answersByUid: {
    type: Object,
    required: true
  }
})

const emit = defineEmits(['select'])

function isAnswered(question) {
  const answer = props.answersByUid[question.questionUid]
  if (!answer) return false
  if (question.type === 'subjective') {
    return Boolean(String(answer.subjectiveAnswer || '').trim())
  }
  return Boolean(String(answer.selectedOption || '').trim())
}

function isMarked(question) {
  return Boolean(props.answersByUid[question.questionUid]?.isMarked)
}

function answerCardAriaLabel(question) {
  const states = []
  if (props.currentQuestionUid === question.questionUid) states.push('当前题')
  if (isAnswered(question)) states.push('已作答')
  if (isMarked(question)) states.push('已标记')
  return `第 ${question.id} 题${states.length ? `，${states.join('，')}` : ''}`
}
</script>

<template>
  <section class="exam-answer-card">
    <div class="answer-card-head">
      <h3>答题卡</h3>
      <p>点击题号可快速跳转。</p>
    </div>

    <div class="answer-card-legend" aria-label="答题卡图例">
      <span class="legend-item current">当前题</span>
      <span class="legend-item answered">已作答</span>
      <span class="legend-item marked">已标记</span>
    </div>

    <div class="answer-card-grid">
      <button
        v-for="question in questions"
        :key="question.questionUid"
        type="button"
        class="answer-card-item"
        :class="{
          current: currentQuestionUid === question.questionUid,
          answered: isAnswered(question),
          marked: isMarked(question)
        }"
        :aria-label="answerCardAriaLabel(question)"
        @click="emit('select', question.questionUid)"
      >
        <span v-if="isAnswered(question)" class="answered-badge" aria-hidden="true">✓</span>
        <span class="answer-card-no">{{ question.id }}</span>
        <small class="answer-card-type">{{ question.type === 'subjective' ? '主' : '客' }}</small>
      </button>
    </div>
  </section>
</template>

<style scoped>
.exam-answer-card {
  border: 1px solid #dbe3ee;
  border-radius: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  padding: 1rem;
  display: grid;
  gap: 0.8rem;
}

.answer-card-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 0.94rem;
}

.answer-card-head p {
  margin: 0.26rem 0 0;
  color: #64748b;
  font-size: 0.8rem;
  line-height: 1.5;
}

.answer-card-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  border-radius: 999px;
  padding: 0.28rem 0.58rem;
  font-size: 0.72rem;
  font-weight: 700;
  border: 1px solid #dbe3ee;
  color: #475569;
  background: #ffffff;
}

.legend-item.current {
  border-color: #2563eb;
  background: #eff6ff;
  color: #1d4ed8;
}

.legend-item.answered {
  border-color: #16a34a;
  background: #dcfce7;
  color: #166534;
}

.legend-item.marked {
  border-color: #fdba74;
  background: #fff7ed;
  color: #c2410c;
}

.answer-card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(60px, 1fr));
  gap: 0.55rem;
}

.answer-card-item {
  position: relative;
  min-height: 56px;
  border: 1px solid #dbe3ee;
  border-radius: 12px;
  background: #ffffff;
  color: #334155;
  display: grid;
  place-items: center;
  gap: 0.08rem;
  cursor: pointer;
  transition: all 0.18s ease;
}

.answer-card-item:hover {
  border-color: #93c5fd;
  background: #eff6ff;
}

.answer-card-item.current {
  border-color: #2563eb;
  background: #2563eb;
  color: #ffffff;
  box-shadow: 0 10px 18px rgba(37, 99, 235, 0.22);
}

.answer-card-item.answered {
  border-color: #16a34a;
  background: linear-gradient(180deg, #dcfce7 0%, #f0fdf4 100%);
  color: #166534;
  box-shadow: inset 0 0 0 1px rgba(22, 163, 74, 0.08);
}

.answer-card-item.marked {
  position: relative;
}

.answer-card-item.marked::after {
  content: '';
  position: absolute;
  top: 7px;
  right: 7px;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #f97316;
}

.answer-card-item.current.answered {
  background: #2563eb;
  color: #ffffff;
}

.answered-badge {
  position: absolute;
  top: 6px;
  left: 6px;
  width: 16px;
  height: 16px;
  border-radius: 999px;
  background: #15803d;
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 0.64rem;
  font-weight: 900;
  line-height: 1;
  box-shadow: 0 4px 10px rgba(21, 128, 61, 0.2);
}

.answer-card-item.current .answered-badge {
  background: #ffffff;
  color: #1d4ed8;
}

.answer-card-no {
  font-size: 1rem;
  font-weight: 800;
  line-height: 1;
}

.answer-card-type {
  font-size: 0.62rem;
  line-height: 1;
}
</style>
