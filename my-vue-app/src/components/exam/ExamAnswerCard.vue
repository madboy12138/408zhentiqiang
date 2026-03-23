<script setup>
import { computed } from 'vue'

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

function formatRangeText(list) {
  if (!list.length) return ''
  const first = list[0]?.id
  const last = list[list.length - 1]?.id
  if (!first && !last) return ''
  return first === last ? `${first}` : `${first}-${last}`
}

const questionSections = computed(() => {
  const objectiveQuestions = props.questions.filter((question) => question.type !== 'subjective')
  const subjectiveQuestions = props.questions.filter((question) => question.type === 'subjective')
  const sections = []

  if (objectiveQuestions.length) {
    sections.push({
      key: 'objective',
      title: `客观题 (${formatRangeText(objectiveQuestions)})`,
      questions: objectiveQuestions
    })
  }

  if (subjectiveQuestions.length) {
    sections.push({
      key: 'subjective',
      title: `主观题 (${formatRangeText(subjectiveQuestions)})`,
      questions: subjectiveQuestions
    })
  }

  return sections
})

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
      <span class="legend-item current"><i class="legend-dot"></i>当前题</span>
      <span class="legend-item answered"><i class="legend-dot"></i>已作答</span>
      <span class="legend-item marked"><i class="legend-dot"></i>已标记</span>
    </div>

    <div class="answer-card-scroll">
      <section v-for="section in questionSections" :key="section.key" class="answer-card-section">
        <header class="answer-card-section-head">
          <h4>{{ section.title }}</h4>
        </header>

        <div class="answer-card-grid">
          <button
            v-for="question in section.questions"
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
            <span class="answer-card-no">{{ question.id }}</span>
          </button>
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.exam-answer-card {
  border: 1px solid rgba(226, 232, 240, 0.9);
  border-radius: 22px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(248, 250, 252, 0.96) 100%);
  padding: 1rem 1rem 0.95rem;
  display: grid;
  grid-template-rows: auto auto minmax(0, 1fr);
  gap: 0.9rem;
  min-height: 0;
  max-height: min(42rem, calc(100vh - 11rem));
  overflow: hidden;
  box-shadow: 0 18px 42px rgba(15, 23, 42, 0.06);
}

.answer-card-head h3 {
  margin: 0;
  color: #0f172a;
  font-size: 0.98rem;
}

.answer-card-head p {
  margin: 0.26rem 0 0;
  color: #64748b;
  font-size: 0.8rem;
  line-height: 1.6;
}

.answer-card-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.38rem;
  font-size: 0.74rem;
  font-weight: 700;
  color: #475569;
}

.legend-dot {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 999px;
  background: #cbd5e1;
  flex: 0 0 auto;
}

.legend-item.current .legend-dot {
  background: #2563eb;
}

.legend-item.answered .legend-dot {
  background: #0f766e;
}

.legend-item.marked .legend-dot {
  background: #f59e0b;
}

.answer-card-scroll {
  min-height: 0;
  max-height: 100%;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 0.15rem;
  display: grid;
  gap: 1rem;
  scrollbar-width: thin;
  scrollbar-color: rgba(148, 163, 184, 0.6) transparent;
  scrollbar-gutter: stable;
}

.answer-card-scroll::-webkit-scrollbar {
  width: 6px;
}

.answer-card-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: rgba(148, 163, 184, 0.6);
}

.answer-card-section {
  display: grid;
  gap: 0.65rem;
}

.answer-card-section-head h4 {
  margin: 0;
  color: #334155;
  font-size: 0.76rem;
  font-weight: 800;
  letter-spacing: 0.03em;
}

.answer-card-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0.48rem;
}

.answer-card-item {
  position: relative;
  min-height: 46px;
  border: 1px solid rgba(226, 232, 240, 0.95);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.96);
  color: #475569;
  display: inline-grid;
  place-items: center;
  cursor: pointer;
  transition: all 0.18s ease;
}

.answer-card-item:hover {
  border-color: rgba(59, 130, 246, 0.28);
  background: #f8fbff;
  transform: translateY(-1px);
}

.answer-card-item.current {
  border-color: #2563eb;
  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%);
  color: #ffffff;
  box-shadow: 0 12px 24px rgba(37, 99, 235, 0.24);
}

.answer-card-item.answered {
  border-color: rgba(15, 118, 110, 0.16);
  background: #f0fdfa;
  color: #0f766e;
}

.answer-card-item.current.answered {
  border-color: #2563eb;
  background: linear-gradient(180deg, #3b82f6 0%, #2563eb 100%);
  color: #ffffff;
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
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(255, 255, 255, 0.92);
}

  .answer-card-no {
    font-size: 1rem;
    font-weight: 800;
    line-height: 1;
  }

@media (max-width: 1100px) {
  .exam-answer-card {
    max-height: none;
  }
}
</style>
