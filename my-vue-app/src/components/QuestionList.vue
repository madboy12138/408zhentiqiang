<script setup>
/**
 * QuestionList
 * 年份模式题目列表组件，包含选择题矩阵与大题列表。
 */
import { computed, ref } from 'vue'
import { getSyllabusPointName } from '../data/questionBank/syllabus'
import { getQuestionStatusLabel, getQuestionStatusToneClass, normalizeQuestionStatus } from '../utils/questionStatus'

const props = defineProps({
  questions: {
    type: Array,
    required: true
  },
  selectedQuestionId: {
    type: Number,
    default: null
  },
  emptyText: {
    type: String,
    default: '暂无题目数据。'
  },
  activeStatusFilter: {
    type: String,
    default: 'all'
  },
  filterMode: {
    type: String,
    default: 'highlight'
  },
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select', 'toggle-wrong', 'require-login'])

const hoveredQuestion = ref(null)
const hoverPosition = ref({ x: 0, y: 0 })

const objectiveQuestions = computed(() => {
  const list = props.questions.filter((question) => question.id <= 40)
  if (props.filterMode !== 'filter' || props.activeStatusFilter === 'all') return list
  return list.filter((question) => isStatusMatched(question))
})

const essayQuestions = computed(() => {
  const list = props.questions.filter((question) => question.id >= 41)
  if (props.filterMode !== 'filter' || props.activeStatusFilter === 'all') return list
  return list.filter((question) => isStatusMatched(question))
})

function selectQuestion(id) {
  emit('select', id)
}

function toggleWrong(questionId) {
  if (!props.isLoggedIn) {
    emit('require-login')
    return
  }
  emit('toggle-wrong', questionId)
}

function isStatusMatched(question) {
  if (props.activeStatusFilter === 'all') return true
  return normalizeQuestionStatus(question.status) === props.activeStatusFilter
}

function subjectTone(subject) {
  const map = {
    ds: 'subject-ds',
    co: 'subject-co',
    os: 'subject-os',
    cn: 'subject-cn'
  }
  return map[subject] || 'subject-default'
}

function stemPreview(text) {
  if (!text) return '暂无题干预览'
  const plain = String(text)
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/[`*_>#~\-]/g, ' ')
    .replace(/\$\$?[\s\S]*?\$\$?/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  return plain.length > 96 ? `${plain.slice(0, 96)}…` : plain
}

function onHoverQuestion(question, event) {
  hoveredQuestion.value = question
  hoverPosition.value = { x: event.clientX + 14, y: event.clientY + 14 }
}

function onMoveHover(event) {
  if (!hoveredQuestion.value) return
  hoverPosition.value = { x: event.clientX + 14, y: event.clientY + 14 }
}

function onLeaveHover() {
  hoveredQuestion.value = null
}
</script>

<template>
  <section class="question-panel">
    <div v-if="questions.length === 0" class="empty-state">
      {{ emptyText }}
    </div>

    <div v-else class="question-layout">
      <section class="group-card">
        <header class="group-head">
          <h3>选择题（1-40）</h3>
          <p>悬停可预览题干摘要，点击进入详情</p>
        </header>

        <div class="objective-grid">
          <div
            v-for="question in objectiveQuestions"
            :key="question.id"
            class="q-cell"
            :class="[
              getQuestionStatusToneClass(question.status),
              subjectTone(question.subject),
              {
                chosen: selectedQuestionId === question.id,
                dimmed: filterMode === 'highlight' && activeStatusFilter !== 'all' && !isStatusMatched(question),
                matched: filterMode === 'highlight' && activeStatusFilter !== 'all' && isStatusMatched(question)
              }
            ]"
          >
            <button
              class="q-main"
              @click="selectQuestion(question.id)"
              @mouseenter="onHoverQuestion(question, $event)"
              @mousemove="onMoveHover"
              @mouseleave="onLeaveHover"
            >
              {{ question.id }}
            </button>
            <button
              class="star-btn"
              :class="{ active: question.isWrongCollected, locked: !isLoggedIn }"
              :title="isLoggedIn ? '收录到错题多刷' : '登录后可加入错题多刷'"
              @click.stop="toggleWrong(question.id)"
            >
              ★
            </button>
            <span class="subject-strip" aria-hidden="true"></span>
          </div>
        </div>
      </section>

      <section class="group-card">
        <header class="group-head">
          <h3>大题（41-47）</h3>
          <p>保持列表阅读体验，便于审题与追踪进度</p>
        </header>

        <ul class="essay-list">
          <li
            v-for="question in essayQuestions"
            :key="question.id"
            class="essay-item"
            :class="{
              chosen: selectedQuestionId === question.id,
              dimmed: filterMode === 'highlight' && activeStatusFilter !== 'all' && !isStatusMatched(question),
              matched: filterMode === 'highlight' && activeStatusFilter !== 'all' && isStatusMatched(question)
            }"
            @click="selectQuestion(question.id)"
          >
            <div class="essay-left">
              <span class="essay-id">{{ question.id }}</span>
              <div>
                <h4>第 {{ question.id }} 题</h4>
                <p>{{ question.title }}</p>
              </div>
            </div>
            <div class="essay-right">
              <button
                class="star-btn"
                :class="{ active: question.isWrongCollected, locked: !isLoggedIn }"
                :title="isLoggedIn ? '收录到错题多刷' : '登录后可加入错题多刷'"
                @click.stop="toggleWrong(question.id)"
              >
                ★
              </button>
              <span class="status" :class="getQuestionStatusToneClass(question.status)">{{ getQuestionStatusLabel(question.status) }}</span>
              <button class="view-btn">查看 →</button>
            </div>
          </li>
        </ul>
      </section>
    </div>

    <Teleport to="body">
      <div
        v-if="hoveredQuestion"
        class="hover-popover"
        :style="{ left: `${hoverPosition.x}px`, top: `${hoverPosition.y}px` }"
      >
        <strong>第 {{ hoveredQuestion.id }} 题</strong>
        <small class="hover-kp">{{ (hoveredQuestion.pointIds || []).map((id) => getSyllabusPointName(id)).join(' / ') || '未分类知识点' }}</small>
        <p>{{ stemPreview(hoveredQuestion.stem) }}</p>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.question-panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 0.9rem;
}

.empty-state {
  border: 1px dashed #dbe3ee;
  border-radius: 8px;
  padding: 1rem;
  color: #64748b;
  font-size: 0.9rem;
  text-align: center;
  margin-bottom: 0.75rem;
}

.question-layout {
  display: grid;
  gap: 0.75rem;
}

.group-card {
  border: 1px solid #e5eaf2;
  border-radius: 12px;
  background: #fbfcfe;
  padding: 0.85rem;
}

.group-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.6rem;
  margin-bottom: 0.65rem;
}

.group-head h3 {
  margin: 0;
  font-size: 0.97rem;
  color: #0f172a;
}

.group-head p {
  margin: 0;
  font-size: 0.78rem;
  color: #64748b;
}

.objective-grid {
  display: grid;
  grid-template-columns: repeat(10, minmax(0, 1fr));
  gap: 0.5rem;
}

.q-cell {
  position: relative;
  overflow: hidden;
  aspect-ratio: 1 / 1;
  border-radius: 10px;
  border: 1px solid rgba(148, 163, 184, 0.45);
  font-size: 0.88rem;
  font-weight: 600;
  color: #334155;
  background: #f8fafc;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.q-cell.dimmed {
  opacity: 0.45;
  filter: grayscale(0.2);
}

.q-cell.matched {
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.16);
}

.q-main {
  width: 100%;
  height: 100%;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.subject-strip {
  position: absolute;
  left: 18%;
  right: 18%;
  bottom: 2px;
  height: 2px;
  border-radius: 999px;
  opacity: 0.7;
  background: #94a3b8;
}

.q-cell.chosen .subject-strip {
  opacity: 1;
}

.q-cell.subject-ds .subject-strip {
  background: #2563eb;
}

.q-cell.subject-co .subject-strip {
  background: #14b8a6;
}

.q-cell.subject-os .subject-strip {
  background: #f97316;
}

.q-cell.subject-cn .subject-strip {
  background: #8b5cf6;
}

.q-cell.subject-default .subject-strip {
  background: #94a3b8;
}

.q-cell:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 16px rgba(15, 23, 42, 0.08);
}

.q-cell.chosen {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2);
}

.essay-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.55rem;
}

.essay-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.8rem;
  padding: 0.7rem;
  border: 1px solid #e5eaf2;
  border-radius: 10px;
  background: #ffffff;
  cursor: pointer;
  transition: all 0.2s ease;
}

.essay-item:hover {
  border-color: #cbd5e1;
  box-shadow: 0 8px 16px rgba(15, 23, 42, 0.06);
}

.essay-item.chosen {
  border-color: #60a5fa;
  background: #f8fbff;
}

.essay-item.dimmed {
  opacity: 0.55;
}

.essay-item.matched {
  border-color: #93c5fd;
  box-shadow: 0 0 0 2px rgba(147, 197, 253, 0.2);
}

.essay-left {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  min-width: 0;
}

.essay-id {
  width: 1.9rem;
  height: 1.9rem;
  flex-shrink: 0;
  border-radius: 999px;
  background: #e8eef8;
  color: #1e3a8a;
  font-size: 0.8rem;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.essay-item h4 {
  margin: 0 0 0.2rem;
  font-size: 0.92rem;
  color: #0f172a;
}

.essay-item p {
  margin: 0;
  color: #475569;
  font-size: 0.84rem;
}

.essay-right {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}

.star-btn {
  width: 1.35rem;
  height: 1.35rem;
  border: 1px solid #d6deea;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.85);
  color: #9aa7ba;
  font-size: 0.72rem;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.18s ease;
}

.q-cell > .star-btn {
  position: absolute;
  top: 0.22rem;
  right: 0.22rem;
}

.star-btn:hover {
  border-color: #f59e0b;
  color: #d97706;
}

.star-btn.active {
  border-color: #f59e0b;
  background: #fff7ed;
  color: #d97706;
  animation: star-pop 0.22s ease-out;
}

.star-btn.locked {
  border-style: dashed;
}

@keyframes star-pop {
  0% {
    transform: scale(1);
  }
  45% {
    transform: scale(1.2);
  }
  100% {
    transform: scale(1);
  }
}

.status {
  min-width: 2.5rem;
  text-align: center;
  font-size: 0.74rem;
  border-radius: 999px;
  padding: 0.2rem 0.42rem;
  border: 1px solid transparent;
}

.status-unseen {
  background: #eef2f7;
  color: #64748b;
  border-color: #d5dde9;
}

.status-learned {
  background: var(--status-learned-bg);
  color: var(--status-learned-text);
  border-color: #86efac;
}

.status-fuzzy {
  background: var(--status-fuzzy-bg);
  color: var(--status-fuzzy-text);
  border-color: #fdba74;
}

.status-wrong {
  background: var(--status-wrong-bg);
  color: var(--status-wrong-text);
  border-color: #fca5a5;
}

.view-btn {
  white-space: nowrap;
  background: #ffffff;
  color: #1e293b;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  padding: 0.34rem 0.64rem;
  font-size: 0.84rem;
  transition: all 0.2s ease;
}

.view-btn:hover {
  border-color: #2563eb;
  color: #1d4ed8;
  background: #eff6ff;
}

:global(.hover-popover) {
  position: fixed;
  z-index: 80;
  width: min(320px, 78vw);
  background: rgba(15, 23, 42, 0.92);
  color: #f8fafc;
  border-radius: 10px;
  padding: 0.62rem 0.68rem;
  pointer-events: none;
  box-shadow: 0 12px 24px rgba(2, 6, 23, 0.3);
  backdrop-filter: blur(4px);
}

:global(.hover-popover strong) {
  display: block;
  font-size: 0.78rem;
  margin-bottom: 0.2rem;
  opacity: 0.92;
}

:global(.hover-popover .hover-kp) {
  display: inline-flex;
  margin-bottom: 0.24rem;
  border-radius: 999px;
  border: 1px solid rgba(203, 213, 225, 0.4);
  background: rgba(148, 163, 184, 0.18);
  color: #e2e8f0;
  padding: 0.08rem 0.36rem;
  font-size: 0.68rem;
}

:global(.hover-popover p) {
  margin: 0;
  font-size: 0.83rem;
  line-height: 1.45;
}

@media (max-width: 900px) {
  .objective-grid {
    grid-template-columns: repeat(8, minmax(0, 1fr));
  }

  .group-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 0.2rem;
  }

  .essay-item {
    flex-direction: column;
    align-items: flex-start;
  }

  .essay-right {
    width: 100%;
    justify-content: space-between;
  }
}

@media (max-width: 560px) {
  .objective-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}
</style>
