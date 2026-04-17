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
  padding: 10px 20px 20px;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 16px;
  min-height: 0;
  max-height: none;
  overflow: hidden;
}

.answer-card-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  padding: 8px 12px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.5));
  border-radius: 12px;
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.6));
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 700;
  color: #475569;
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #cbd5e1;
  box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);
}

.legend-item.current .legend-dot {
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
}

.legend-item.answered .legend-dot {
  background: linear-gradient(135deg, #34d399, #10b981);
}

.legend-item.marked .legend-dot {
  background: linear-gradient(135deg, #fbbf24, #f59e0b);
}

.answer-card-scroll {
  min-height: 0;
  max-height: 100%;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 4px;
  display: grid;
  gap: 20px;
  scrollbar-width: thin;
}

.answer-card-section {
  display: grid;
  gap: 12px;
}

.answer-card-section-head h4 {
  margin: 0;
  color: #64748b;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.answer-card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(44px, 1fr));
  gap: 10px;
}

.answer-card-item {
  position: relative;
  aspect-ratio: 1;
  min-height: 44px;
  border: 1px solid var(--glass-border, rgba(255, 255, 255, 0.8));
  border-radius: 12px;
  background: var(--glass-panel, rgba(255, 255, 255, 0.6));
  color: #475467;
  display: inline-grid;
  place-items: center;
  cursor: pointer;
  backdrop-filter: blur(8px);
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.02);
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

.answer-card-item:hover {
  transform: translateY(-2px);
  border-color: rgba(59, 130, 246, 0.4);
  background: rgba(239, 246, 255, 0.8);
  color: #2563eb;
  box-shadow: 0 6px 12px rgba(59, 130, 246, 0.1);
}

.answer-card-item.answered {
  border-color: rgba(16, 185, 129, 0.2);
  background: rgba(236, 253, 245, 0.7);
  color: #059669;
}

.answer-card-item.current {
  border: none;
  background: linear-gradient(135deg, #60a5fa, #3b82f6);
  color: #ffffff;
  box-shadow: 0 4px 16px rgba(59, 130, 246, 0.35);
  font-weight: 800;
  transform: translateY(-1px);
}

.answer-card-item.marked::after {
  content: '';
  position: absolute;
  top: -2px;
  right: -2px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: linear-gradient(135deg, #fbbf24, #f59e0b);
  box-shadow: 0 0 0 2px #ffffff, 0 2px 4px rgba(245, 158, 11, 0.4);
}

.answer-card-no {
  font-size: 15px;
  font-weight: 700;
  line-height: 1;
}

@media (max-width: 1100px) {
  .exam-answer-card {
    max-height: none;
  }
}
</style>
