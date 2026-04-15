<script setup>
import { computed } from 'vue'
import { buildAnswerCardSections, isQuestionAnswered } from '../../question-types/registry'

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
  return buildAnswerCardSections(props.questions).map((section) => ({
    ...section,
    title: `${section.title} (${formatRangeText(section.questions)})`
  }))
})

function isAnswered(question) {
  return isQuestionAnswered(question, props.answersByUid[question.questionUid] || {})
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
  <section class="exam-answer-card learn-workspace-card">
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
  padding: 24px 20px 20px;
  display: grid;
  grid-template-rows: auto auto minmax(0, 1fr);
  gap: 16px;
  min-height: 0;
  max-height: none;
  overflow: hidden;
}

.answer-card-head h3 {
  margin: 0;
  color: #1f2937;
  font-size: 18px;
  line-height: 1.4;
}

.answer-card-head p {
  margin: 6px 0 0;
  color: #8c8c8c;
  font-size: 13px;
  line-height: 1.6;
}

.answer-card-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 700;
  color: #667085;
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #cbd5e1;
  flex: 0 0 auto;
}

.legend-item.current .legend-dot {
  background: var(--learn-primary);
}

.legend-item.answered .legend-dot {
  background: var(--learn-success-text);
}

.legend-item.marked .legend-dot {
  background: var(--learn-warning-text);
}

.answer-card-scroll {
  min-height: 0;
  max-height: 100%;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 4px;
  display: grid;
  gap: 16px;
  scrollbar-width: none;
}

.answer-card-scroll::-webkit-scrollbar {
  display: none;
}

.answer-card-section {
  display: grid;
  gap: 10px;
}

.answer-card-section-head h4 {
  margin: 0;
  color: #667085;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.03em;
}

.answer-card-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}

.answer-card-item {
  position: relative;
  min-height: 38px;
  border: 1px solid #eaecef;
  border-radius: 8px;
  background: #ffffff;
  color: #475467;
  display: inline-grid;
  place-items: center;
  cursor: pointer;
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease,
    box-shadow 0.18s ease;
}

.answer-card-item:hover {
  border-color: #4f80ff;
  background: #f5f8ff;
  color: #4f80ff;
}

.answer-card-item.current {
  border-color: #4f80ff;
  background: #4f80ff;
  color: #ffffff;
  box-shadow: none;
}

.answer-card-item.answered {
  border-color: #d9efe2;
  background: #f4fbf7;
  color: #1d7a46;
}

.answer-card-item.current.answered {
  border-color: #4f80ff;
  background: #4f80ff;
  color: #ffffff;
}

.answer-card-item.marked {
  position: relative;
}

.answer-card-item.marked::after {
  content: '';
  position: absolute;
  top: 5px;
  right: 5px;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #f97316;
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.92);
}

.answer-card-no {
  font-size: 15px;
  font-weight: 800;
  line-height: 1;
}

@media (max-width: 1100px) {
  .exam-answer-card {
    max-height: none;
  }
}
</style>
