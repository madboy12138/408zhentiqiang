<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listExamDefinitions } from '@408zhentiqiang/frontend-shared/exams'
import {
  buildRedirectLocationWithExam,
  resolveExamSelectionRedirectTarget
} from '../router/examRouteContext'

const route = useRoute()
const router = useRouter()

const exams = computed(() => listExamDefinitions())
const redirectTarget = computed(() => resolveExamSelectionRedirectTarget(route.query))

function formatSections(exam) {
  return (Array.isArray(exam?.sections) ? exam.sections : [])
    .map((section) => String(section?.label || '').trim())
    .filter(Boolean)
    .join(' / ')
}

function handleSelectExam(examCode) {
  router.replace(buildRedirectLocationWithExam(redirectTarget.value, examCode))
}
</script>

<template>
  <section class="exam-selection-view">
    <header class="selection-header">
      <span class="eyebrow">选择考试</span>
      <h2>先确认这次要进入哪套考试</h2>
      <p>学习、错题和模考都会在当前考试范围内单独记录。</p>
    </header>

    <div class="exam-grid">
      <button
        v-for="exam in exams"
        :key="exam.code"
        type="button"
        class="exam-card"
        @click="handleSelectExam(exam.code)"
      >
        <div class="exam-card-head">
          <strong>{{ exam.code }}</strong>
          <span>{{ exam.totalScore }} 分</span>
        </div>
        <h3>{{ exam.name }}</h3>
        <p>{{ formatSections(exam) }}</p>
        <small>{{ exam.standardDurationMinutes }} 分钟标准时长</small>
      </button>
    </div>
  </section>
</template>

<style scoped>
.exam-selection-view {
  display: grid;
  gap: 1.1rem;
  padding: 0.4rem 0 1rem;
}

.selection-header {
  display: grid;
  gap: 0.45rem;
}

.eyebrow {
  display: inline-flex;
  width: fit-content;
  align-items: center;
  padding: 0.28rem 0.62rem;
  border-radius: 999px;
  background: rgba(219, 234, 254, 0.9);
  color: #1d4ed8;
  font-size: 0.76rem;
  font-weight: 700;
}

.selection-header h2,
.selection-header p {
  margin: 0;
}

.selection-header h2 {
  color: #0f172a;
  font-size: 1.5rem;
}

.selection-header p {
  color: #475569;
  line-height: 1.7;
}

.exam-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 0.9rem;
}

.exam-card {
  display: grid;
  gap: 0.5rem;
  text-align: left;
  border: 1px solid rgba(191, 219, 254, 0.9);
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96) 0%, rgba(239, 246, 255, 0.92) 100%);
  padding: 1rem;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
  box-shadow: 0 14px 28px rgba(15, 23, 42, 0.05);
}

.exam-card:hover {
  transform: translateY(-1px);
  border-color: rgba(96, 165, 250, 0.95);
  box-shadow: 0 18px 34px rgba(37, 99, 235, 0.1);
}

.exam-card-head {
  display: flex;
  justify-content: space-between;
  gap: 0.75rem;
  align-items: center;
  color: #1d4ed8;
  font-size: 0.8rem;
  font-weight: 700;
}

.exam-card h3,
.exam-card p,
.exam-card small {
  margin: 0;
}

.exam-card h3 {
  color: #0f172a;
  font-size: 1.1rem;
}

.exam-card p,
.exam-card small {
  color: #475569;
  line-height: 1.65;
}
</style>
